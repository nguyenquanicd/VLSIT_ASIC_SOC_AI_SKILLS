// Function: Prepare a comment-free Verilog/SystemVerilog source snapshot.
// Author: VLSI Technology
// GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
// Usage: vlsit_rtl_prepare RTL_DIR --prepare NEW_SCRATCH_DIR
// Exit: 0 success; 2 invalid input or preparation failure.

use std::env;
use std::fs::{self, OpenOptions};
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::process::ExitCode;

const USAGE: &str = "Usage: vlsit_rtl_prepare RTL_DIR --prepare NEW_SCRATCH_DIR";

fn string_end(source: &[u8], mut index: usize) -> Option<usize> {
    while let Some(byte) = source.get(index) {
        match byte {
            b'"' => return Some(index + 1),
            b'\\' => index += 2,
            _ => index += 1,
        }
    }
    None
}

fn is_identifier_space(byte: u8) -> bool {
    matches!(byte, b' ' | b'\t' | b'\n' | b'\r' | 0x0b | 0x0c)
}

fn without_comments(mut source: Vec<u8>) -> Result<Vec<u8>, String> {
    let mut index = 0;
    while index < source.len() {
        let end = match source[index..] {
            [b'"', ..] => {
                index = string_end(&source, index + 1).unwrap_or(index + 1);
                continue;
            }
            [b'\\', ..] => {
                index += 1;
                while index < source.len() && !is_identifier_space(source[index]) {
                    index += 1;
                }
                continue;
            }
            [b'/', b'/', ..] => source[index..]
                .iter()
                .position(|byte| matches!(byte, b'\r' | b'\n'))
                .map_or(source.len(), |offset| index + offset),
            [b'/', b'*', ..] => source[index + 2..]
                .windows(2)
                .position(|pair| pair == b"*/")
                .map(|offset| index + 4 + offset)
                .ok_or_else(|| format!("unterminated block comment at offset {index}"))?,
            _ => {
                index += 1;
                continue;
            }
        };
        for byte in &mut source[index..end] {
            if !matches!(byte, b'\r' | b'\n') {
                *byte = b' ';
            }
        }
        index = end;
    }
    Ok(source)
}

fn is_rtl(path: &Path) -> bool {
    path.extension()
        .and_then(|ext| ext.to_str())
        .is_some_and(|ext| {
            ["v", "sv", "vh", "svh"]
                .iter()
                .any(|item| ext.eq_ignore_ascii_case(item))
        })
}

fn collect(directory: &Path, files: &mut Vec<PathBuf>) -> io::Result<()> {
    for entry in fs::read_dir(directory)? {
        let entry = entry?;
        let path = entry.path();
        let kind = entry.file_type()?;
        if kind.is_dir() {
            #[cfg(windows)]
            {
                use std::os::windows::fs::MetadataExt;
                // Do not recurse through directory junctions or other reparse points.
                if entry.metadata()?.file_attributes() & 0x400 != 0 {
                    continue;
                }
            }
            collect(&path, files)?;
        } else if is_rtl(&path) && path.is_file() {
            files.push(path);
        }
    }
    Ok(())
}

fn prepare(root: &Path, destination: &Path) -> Result<(), Box<dyn std::error::Error>> {
    let root = root.canonicalize()?;
    if !root.is_dir() {
        return Err("RTL_DIR is not a directory".into());
    }
    let name = destination
        .file_name()
        .ok_or("expected a new scratch directory name")?;
    let parent = destination
        .parent()
        .filter(|path| !path.as_os_str().is_empty());
    let destination = parent.unwrap_or(Path::new(".")).canonicalize()?.join(name);
    if destination.starts_with(&root) {
        return Err("the scratch directory must be outside RTL_DIR".into());
    }
    let mut files = Vec::new();
    collect(&root, &mut files)?;
    if files.is_empty() {
        return Err(format!("no Verilog/SystemVerilog files under {}", root.display()).into());
    }
    files.sort();
    fs::create_dir(&destination)?;
    for file in &files {
        let relative = file.strip_prefix(&root)?;
        let cleaned = without_comments(fs::read(file)?)
            .map_err(|error| format!("{}: {error}", relative.display()))?;
        let target = destination.join(relative);
        fs::create_dir_all(target.parent().ok_or("missing output parent")?)?;
        OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(target)?
            .write_all(&cleaned)?;
    }
    println!(
        "RESULT: PASS ({} comment-free RTL files in {})",
        files.len(),
        destination.display()
    );
    Ok(())
}

fn main() -> ExitCode {
    let args: Vec<_> = env::args_os().skip(1).collect();
    match args.as_slice() {
        [help] if help == "--help" || help == "-h" => {
            println!("{USAGE}");
            ExitCode::SUCCESS
        }
        [root, flag, destination] if flag == "--prepare" => {
            match prepare(Path::new(root), Path::new(destination)) {
                Ok(()) => ExitCode::SUCCESS,
                Err(error) => {
                    eprintln!("error: {error}");
                    ExitCode::from(2)
                }
            }
        }
        _ => {
            eprintln!("{USAGE}");
            ExitCode::from(2)
        }
    }
}

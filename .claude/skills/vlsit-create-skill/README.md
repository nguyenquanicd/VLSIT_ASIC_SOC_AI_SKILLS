# vlsit-create-skill

<!-- VLSIT_TERMINOLOGY_START -->
**EN:** Read the [local glossary](reference/vlsit_glossary.md) for expansions and context. Common terms used here are defined below.

**VI:** Xem [bảng thuật ngữ của skill](reference/vlsit_glossary.md) để hiểu đầy đủ và tránh nhầm ngữ cảnh. Các từ chính được giải thích dưới đây.

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| RTL | Register-Transfer Level | Mức mô tả phần cứng bằng thanh ghi và logic tổ hợp. |

<!-- VLSIT_TERMINOLOGY_END -->
Creates a new skill in the house format: `SKILL.md` (workflow), `rule.md` (numbered rules), `reference/`, `scripts/`. Interviews the user, offers design options with advantages and disadvantages, then validates and mirrors the skill from the Claude Code canonical tree to `.agents/skills/` for Codex and `.dsh/skills/` for this repository's DeepSeek Harness setup with `scripts/vlsit_skillkit.py` (Python standard library only). `scripts/vlsit_skill_semantics.py` then adds an AI-readable structure (progress checklist, rule map, contents lists, forward-slash paths) and proves with `compare` that no rule, script or link changed.

Tạo skill mới theo chuẩn: `SKILL.md` (quy trình), `rule.md` (rule có ID), `reference/`, `scripts/`. Skill phỏng vấn người dùng, đưa phương án thiết kế kèm ưu nhược điểm, rồi kiểm tra và đồng bộ từ cây chuẩn Claude Code sang `.agents/skills/` cho Codex và `.dsh/skills/` cho cấu hình DeepSeek Harness của repository này bằng `scripts/vlsit_skillkit.py` (chỉ dùng thư viện chuẩn Python). `scripts/vlsit_skill_semantics.py` bổ sung cấu trúc dễ đọc cho AI model (checklist tiến độ, bản đồ rule, mục lục cho file reference dài, đường dẫn dùng `/`) và dùng `compare` chứng minh không rule, script hay link nào bị đổi.

`new --with-launcher` scaffolds PowerShell and POSIX launchers beside the Python starter. Both can choose an equivalent packaged Rust backend. See the [script writing guide](reference/vlsit_writing_scripts.md#another-runtime). / `new --with-launcher` tạo launcher PowerShell và POSIX bên cạnh script Python mẫu. Hai launcher có thể chọn backend Rust tương đương đã được đóng gói. Xem hướng dẫn viết script.

Claude Code: `/vlsit-create-skill`; Codex: `$vlsit-create-skill`; DeepSeek Harness: `/vlsit-create-skill`; or describe the task naturally. / Claude Code: `/vlsit-create-skill`; Codex: `$vlsit-create-skill`; DeepSeek Harness: `/vlsit-create-skill`; hoặc mô tả trực tiếp yêu cầu.

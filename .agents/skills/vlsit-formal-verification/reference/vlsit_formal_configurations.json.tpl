{
  "parameters": {
    "FIFO_DEPTH": {"source": "IP specification, FIFO parameter table", "options": ["4", "8"]}
  },
  "configurations": {
    "depth_4": {
      "source": "IP specification, FIFO parameter constraints",
      "parameters": {"FIFO_DEPTH": "4"},
      "runs": [{"inventory": "depth_4/inventory.csv", "results": "depth_4/run/results.json"}]
    },
    "depth_8": {
      "source": "IP specification, FIFO parameter constraints",
      "parameters": {"FIFO_DEPTH": "8"},
      "runs": [{"inventory": "depth_8/inventory.csv", "results": "depth_8/run/results.json"}]
    }
  }
}

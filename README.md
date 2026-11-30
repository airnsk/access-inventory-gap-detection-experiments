# Access inventory gap detection experiments

| Experiment | Cases | Files |
| --- | ---: | --- |
| Tool descriptions | 100 | [Inputs and labels](experiments/description/cases.json), [Qwen](experiments/description/qwen.jsonl), [GigaChat](experiments/description/gigachat.jsonl), [case scores](experiments/description/case_scores.csv) |
| Tool responses | 29 | [Inputs](experiments/response/inputs.json), [labels](experiments/response/gold.json), [Qwen](experiments/response/qwen4b-vulkan/records.jsonl), [case scores](experiments/response/case_scores.csv) |

Recompute the results with Python 3.10 or later.

```sh
python experiments/description/score.py qwen
python experiments/description/score.py gigachat
python experiments/response/rescore.py
```

The tool-response corpus includes synthetic contact strings and test fixtures from [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp/tree/8c43179464d368a6a3c7f8ce2ee024e1e736b795). The [fixture provenance](experiments/response/upstream/provenance.csv) and the [upstream license](experiments/response/upstream/LICENSE) are included.

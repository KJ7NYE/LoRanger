# Tools

| Script | Does |
|---|---|
| `merge_sd_logs.py` | Combines every session on a microSD card into one CSV per log channel |
| `sd_log_stats.py` | Prints general statistics from the merged files |

```
python merge_sd_logs.py E:\ -o C:\Logs\run1
python sd_log_stats.py C:\Logs\run1 --report C:\Logs\run1\stats.txt
```

Usage and output are documented in [Documents/TOOLS.md](../Documents/TOOLS.md).

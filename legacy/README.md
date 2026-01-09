# Legacy Implementation

This directory contains the original monolithic YouTube video upload script.

## script.py

The original working implementation that:
- Reads quotes from text files
- Generates video overlays with dynamic text positioning
- Uploads to YouTube with resumable uploads

**Usage:**
```bash
python legacy/script.py
```

**Status:** Maintained as fallback implementation until full feature parity with new agentic architecture.

**Migration Note:** This will be deprecated once the Command → Agent → Approval → Executor pipeline supports all script.py features with CLI compatibility.

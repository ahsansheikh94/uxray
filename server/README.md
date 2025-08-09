## uxray-poc

A Python Flask app that analyzes Figma prototypes for UX issues using Nielsen's 10 heuristics.

### Features
- Accepts a public Figma prototype URL and extracts the file key
- Fetches the document structure via Figma API `/v1/files/{file_key}`
- Summarizes pages/frames, text styles, and interactive components
- Sends the summary to OpenAI GPT-4o to generate a heuristic audit
- Saves the audit as Markdown to `reports/` with `{figma_file_key}-{timestamp}.md`

### Requirements
- Python 3.9+

### Setup
1. Clone this repo and `cd` into the project directory.
2. Create and activate a virtual environment.
   ```bash
python3 -m venv .venv
source .venv/bin/activate
   ```
3. Install dependencies.
   ```bash
pip install -r requirements.txt
   ```
4. Create a `.env` file from `.env.example` and set your keys.
   ```bash
cp .env.example .env
   ```
   Set values:
   - `FIGMA_API_KEY`: Your Figma personal access token
   - `OPENAI_API_KEY`: Your OpenAI API key
   - `PORT` (optional): Defaults to 5000

### Running the App
```bash
python app.py
```

You should see Flask start on `http://0.0.0.0:5000`.

Health check:
```bash
curl -s http://localhost:5000/ | jq
```

### Analyze a Figma Prototype
Use a public (or token-accessible) Figma file/prototype URL.

```bash
curl -X POST http://localhost:5000/analyze \
  -H 'Content-Type: application/json' \
  -d '{
        "figma_url": "https://www.figma.com/file/FILE_KEY/Name?node-id=0-1"
      }'
```

Response example:
```json
{
  "file_key": "FILE_KEY",
  "report_path": "/abs/path/to/reports/FILE_KEY-20240101-120000.md",
  "preview": "High-level findings..."
}
```

### Notes
- The app heuristically identifies interactive components from node names/types; results may vary by naming conventions.
- The `reports/` directory is auto-created on first run.



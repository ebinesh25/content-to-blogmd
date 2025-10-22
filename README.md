# LeetCode → Obsidian Exporter

A microservice and file-watcher tool to transform your LeetCode problem descriptions and solutions into polished Markdown notes for Obsidian. Powered by the Google Generative AI (Gemini) API.

## Features

- **File Watcher**
  - Monitors a Markdown file (default: `prompt.md`) for changes.
  - Parses structured content (JSON or Markdown sections).
  - Generates a detailed, blog-style explanation of your solution with multiple approaches, complexity analysis, and takeaways.
  - Saves the output as a Markdown file in your Obsidian vault.
  - Logs generation details for troubleshooting (`generation_log.json`).

- **Web Interface**
  - Interactive form to paste problem description, URL, solution code, and optional resources.
  - Live preview of the generated note.
  - One-click save to your Obsidian vault.

## Project Structure

```
.
├── app.py                  # Main application: Flask server & file watcher
├── templates
│   └── index.html          # Web UI template (Bootstrap 5)
├── prompt.md               # Input file monitored by file watcher
├── requirements.txt        # Python dependencies
├── setup.sh                # Automated setup & deployment script
├── generation_log.json     # History of recent generations (auto-created)
└── readme.md               # This file
```

## Getting Started

### Prerequisites

- Python 3.8+
- pip
- A Google Generative AI (Gemini) API key
- An existing Obsidian vault path

### Installation

1. Clone the repo:
   ```bash
   git clone <repository-url>
   cd <project-directory>
   ```

2. Install dependencies:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. Create a `.env` file in the project root:
   ```text
   GEMINI_API_KEY=your_gemini_api_key
   OBSIDIAN_VAULT=/full/path/to/your/obsidian/vault
   WATCH_FILE=prompt.md
   PORT=5055             # optional, defaults to 5055
   ```

4. (Optional) Make `setup.sh` executable and run it to deploy as a systemd service:
   ```bash
   chmod +x setup.sh
   ./setup.sh
   ```

## Usage

> **Note:** Running `app.py` starts both the file watcher and the web server.

```bash
python app.py
```

### File Watcher Mode

1. Ensure `prompt.md` exists and is formatted (see **Input Format**).
2. Edit and save `prompt.md`—the watcher auto-generates a note in your vault.

### Web Interface Mode

1. Open your browser at `http://127.0.0.1:<PORT>` (default `5055`).
2. Fill out the form fields:
   - **Problem Description**: Paste the full LeetCode problem.
   - **Problem URL**: Link to the problem.
   - **Solution Code**: Your code with comments marking approaches (`# Approach 1`, etc.).
   - **Additional Resources** (optional): Links and notes.
3. Click **Generate & Save to Obsidian** to preview and save.

## Input Format (`prompt.md`)

You can structure the content as **JSON**:

```json
{
  "title": "Two Sum",
  "question": "Given an array of integers...",
  "link": "https://leetcode.com/problems/two-sum/",
  "code": "class Solution: ...",
  "resources": "- https://example.com/tutorial",
  "resource_notes": "Detailed tutorial on hash map usage"
}
```

Or use **Markdown** with headers:

```markdown
# Title
Two Sum

# Question
Given an array of integers...

# Link
https://leetcode.com/problems/two-sum/

# Code
```python
class Solution:
    ...
```

# Resources
- https://example.com/tutorial

# Resource Notes
Explained hash map strategy
```

Sections are case-insensitive and automatically mapped.

## How It Works

1. **Watcher**: `PromptFileHandler` detects changes in `WATCH_FILE`.
2. **Parsing**: `parse_prompt_content` converts JSON or Markdown into a dict.
3. **Generation**: `generate_explanation` builds a prompt and calls the Gemini API.
4. **Saving**: `save_to_obsidian` writes the generated Markdown to `OBSIDIAN_VAULT`.
5. **Logging**: `save_generation_log` appends to `generation_log.json`.

The Flask app (`app.py` + `templates/index.html`) provides the same flow via a web form.

## Contributing

> Contributions are welcome! Please open issues or submit pull requests.

## License

> No license specified.

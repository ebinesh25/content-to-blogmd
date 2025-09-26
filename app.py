import os
import re
import json
import threading
import time
from dotenv import load_dotenv
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import google.generativeai as genai
from flask import Flask, request, render_template

load_dotenv()

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
file = os.getenv("WATCH_FILE")
app = Flask(__name__)

# File watcher class
class PromptFileHandler(FileSystemEventHandler):
    def __init__(self):
        self.last_modified = 0
        
    def on_modified(self, event):
        if event.src_path.endswith(file):
            # Debounce multiple rapid file changes
            current_time = time.time()
            if current_time - self.last_modified < 1:  # 1 second debounce
                return
            self.last_modified = current_time
            
            print(f"📁 Detected change in {file}")
            self.process_prompt_file()
    
    def process_prompt_file(self):
        try:
            if not os.path.exists(file):
                print(f"❌ {file} file not found")
                return
                
            with open(file, 'r', encoding='utf-8') as f:
                content = f.read().strip()
            
            if not content:
                print("⚠️ prompt.md is empty")
                return
            
            # Parse the prompt.md content
            parsed_data = parse_prompt_content(content)
            
            if not parsed_data:
                print("❌ Could not parse prompt.md content")
                return
            
            print(f"🚀 Generating explanation for: {parsed_data.get('title', 'Unknown Problem')}")
            
            # Generate explanation
            explanation_md = generate_explanation(
                parsed_data.get('question', ''),
                parsed_data.get('link', ''),
                parsed_data.get('code', ''),
                parsed_data.get('resources', ''),
                parsed_data.get('resource_notes', '')
            )
            
            # Save to Obsidian
            problem_name = parsed_data.get('title') or extract_problem_name(parsed_data.get('link', ''))
            saved_file = save_to_obsidian(problem_name, explanation_md)
            
            print(f"✅ Successfully saved to: {saved_file}")
            
            # Save generation log
            save_generation_log(parsed_data, explanation_md, saved_file)
            
        except Exception as e:
            print(f"❌ Error processing prompt.md: {str(e)}")

def parse_prompt_content(content):
    """Parse the structured content from prompt.md"""
    try:
        # Look for JSON format first
        if content.strip().startswith('{'):
            return json.loads(content)
        
        # Parse markdown format with sections
        data = {}
        current_section = None
        current_content = []
        
        lines = content.split('\n')
        
        for line in lines:
            line = line.strip()
            
            # Check for section headers
            if line.startswith('# ') or line.startswith('## '):
                # Save previous section
                if current_section and current_content:
                    data[current_section] = '\n'.join(current_content).strip()
                
                # Start new section
                section_name = line.replace('# ', '').replace('## ', '').lower().strip()
                section_mapping = {
                    'problem': 'question',
                    'question': 'question',
                    'description': 'question',
                    'link': 'link',
                    'url': 'link',
                    'code': 'code',
                    'solution': 'code',
                    'resources': 'resources',
                    'resource links': 'resources',
                    'notes': 'resource_notes',
                    'resource notes': 'resource_notes',
                    'title': 'title'
                }
                current_section = section_mapping.get(section_name, section_name.replace(' ', '_'))
                current_content = []
                
            elif line and current_section:
                current_content.append(line)
        
        # Save final section
        if current_section and current_content:
            data[current_section] = '\n'.join(current_content).strip()
        
        # If no structured format, treat as question
        if not data and content:
            data['question'] = content
        
        return data
        
    except Exception as e:
        print(f"Parse error: {e}")
        return None

def save_generation_log(input_data, result, filename):
    """Save a log of the generation for debugging"""
    log_entry = {
        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
        'input': input_data,
        'output_file': filename,
        'result_length': len(result)
    }
    
    log_file = 'generation_log.json'
    logs = []
    
    if os.path.exists(log_file):
        try:
            with open(log_file, 'r') as f:
                logs = json.load(f)
        except:
            logs = []
    
    logs.append(log_entry)
    
    # Keep only last 50 entries
    logs = logs[-50:]
    
    with open(log_file, 'w') as f:
        json.dump(logs, f, indent=2)

# Initialize file watcher
file_watcher = None

def start_file_watcher():
    global file_watcher
    if file_watcher is None:
        event_handler = PromptFileHandler()
        file_watcher = Observer()
        file_watcher.schedule(event_handler, path='.', recursive=False)
        file_watcher.start()
        print(f"👀 File watcher started - monitoring {file} for changes")


def generate_explanation(question_text, question_link, solution_code, resources=None, resource_notes=None):
    resources_section = ""
    if resources and resources.strip():
        resources_section = f"""

Additional Resources I Used:
{resources}

Resource Notes:
{resource_notes if resource_notes and resource_notes.strip() else "Various helpful materials that aided in understanding and solving this problem."}
"""

    prompt = f"""
You are given a LeetCode problem, its link, and a solution code.

Problem:
{question_text}

Link: {question_link}

Solution Code:
{solution_code}{resources_section}

The code contains comments like 'Approach 1', 'Approach 2', ... 'Approach n' 
which indicate different methods I tried before finalizing the solution.
I will provide a Python solution for a coding problem, which may include multiple approaches commented as `# Approach X` or marked as follow-up / optimized solution.

Your task is to generate a concise, structured blog post following this pattern:

1. Title: Include the problem number and name if provided.
2. Problem Description: Explain the problem clearly in your own words, including 1–2 examples if available.
3. Approach Sections: For each approach in the code:
    - Detect approaches from comments (`# Approach X`, `# Follow-up`, `# Optimized`).
        
    - Decode and explain the approach in simple terms.
        
    - Include the code snippet after the explanation, preserving variable names.
        
    - Mention pros and cons for each approach.
        
4. Complexity Analysis: Provide time and space complexity for each approach.
5. Follow-up / Optimization Notes: If any approach is marked as follow-up or optimized, highlight it separately and explain the improvement over previous approaches.
6. Reflection / Takeaways: Summarize key insights, why the optimized approach is elegant, and lessons learned.

Rules / Notes:

- Only use approaches present in the code; do not invent new ones.
- Each approach must have explanation before the code snippet.
- Format the blog clearly with headings, bullet points, and separate sections for each approach.
- Keep it concise for personal reference notes.
- Highlight any follow-up or optimized approach clearly.

Example Input:

```python
class Solution:
    def moveZeroes(self, nums: List[int]) -None:
        # Approach 1
        # for i in range(len(nums)):
        #     if nums[i] == 0:
        #         for k in range(i, len(nums)-1):
        #             nums[k], nums[k+1] = nums[k+1],nums[k]  

        # Approach 2
        write = 0
        for read in range(len(nums)):
            if nums[read] != 0:
                nums[write] = nums[read]
                write += 1
        while write < len(nums):
            nums[write] = 0
            write += 1

        # Approach 3 - Follow-up
        write = 0
        for read in range(len(nums)):
            if nums[read] != 0:
                nums[read], nums[write] = nums[write], nums[read]
                write += 1
```

Expected Output:

- Title
- Problem Description
- Approach 1 explanation + code snippet
- Approach 2 explanation + code snippet
- Approach 3 explanation (highlighted as Follow-up / Optimized) + code snippet
- Complexity analysis for all approaches
- Reflection / Takeaways

"""
    model = genai.GenerativeModel("gemini-1.5-flash")
    response = model.generate_content(prompt)
    return response.text

def extract_problem_name(link: str) -> str:
    match = re.search(r"problems/([\w-]+)/", link)
    if match:
        return match.group(1).replace("-", " ").title()
    return "LeetCode_Solution"

def save_to_obsidian(problem_name, markdown_content):
    safe_filename = problem_name.replace(" ", "_")
    vault_path = os.getenv("OBSIDIAN_VAULT")
    os.makedirs(vault_path, exist_ok=True)
    file_path = os.path.join(vault_path, f"{safe_filename}.md")
    with open(file_path, "w") as f:
        f.write(markdown_content)
    return file_path

@app.route("/", methods=["GET"])
def home():
    return render_template("index.html")

@app.route("/generate", methods=["POST"])
def generate():
    question = request.form["question"]
    link = request.form["link"]
    code = request.form["code"]
    resources = request.form.get("resources", "")
    resource_notes = request.form.get("resource_notes", "")

    explanation_md = generate_explanation(question, link, code, resources, resource_notes)
    problem_name = extract_problem_name(link)
    saved_file = save_to_obsidian(problem_name, explanation_md)

    return render_template("index.html", result=explanation_md, filename=saved_file)

if __name__ == "__main__":
    # Start the file watcher
    start_file_watcher()
    
    port = int(os.getenv("PORT", 5055))
    print(f"🌐 Web interface available at: http://127.0.0.1:{port}")
    print(f"📝 File watcher monitoring: {file}")
    print(f"📂 Create or edit {file} to auto-generate notes")
    
    try:
        app.run(host="127.0.0.1", port=port)
    except KeyboardInterrupt:
        if file_watcher:
            file_watcher.stop()
            file_watcher.join()
        print("\n👋 Shutting down...")

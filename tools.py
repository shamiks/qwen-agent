# tools.py
import csv
import os
import subprocess
import tempfile
import json
import hashlib
from datetime import datetime
from typing import Dict, Optional
import re

# --- Web Search (ddgs) ---
def web_search_duckduckgo(query: str, max_results: int = 5) -> str:
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
        if not results:
            return f"No results found for: {query}"
        formatted = []
        for i, r in enumerate(results, 1):
            title = r.get('title', 'No title')
            href = r.get('href', 'No link')
            body = r.get('body', 'No description')
            if len(body) > 300:
                body = body[:300] + "..."
            formatted.append(f"{i}. **{title}**\n   URL: {href}\n   {body}\n")
        return "\n".join(formatted)
    except ImportError:
        return "Error: Install ddgs package: pip install ddgs"
    except Exception as e:
        return f"Web search error: {e}"

def web_search(query: str, max_results: int = 5) -> str:
    return f"[Search on {datetime.now().strftime('%Y-%m-%d %H:%M')}]\n\n" + web_search_duckduckgo(query, max_results)

# --- Calculator ---
def calculator(expression: str) -> str:
    try:
        allowed = set("0123456789+-*/().%^ ")
        expr = expression.replace("**", "^")
        if not all(c in allowed for c in expr):
            return "Error: invalid characters"
        expr = expr.replace("^", "**")
        return str(eval(expr, {"__builtins__": {}}))
    except Exception as e:
        return f"Error: {e}"

# --- CSV Reader ---
def read_csv_file(file_path: str, max_rows: int = 50, delimiter: str = ',', encoding: str = 'utf-8') -> str:
    if not os.path.exists(file_path):
        return f"Error: File not found - {file_path}"
    try:
        with open(file_path, 'r', encoding=encoding, newline='') as f:
            reader = csv.reader(f, delimiter=delimiter)
            try:
                headers = next(reader)
            except StopIteration:
                return "Error: File is empty"
            rows = []
            for i, row in enumerate(reader):
                if i >= max_rows:
                    break
                rows.append(row)
            output = [f"File: {file_path}", f"Columns: {', '.join(headers)}",
                      f"Rows shown: {len(rows)}" + (f" (truncated)" if len(rows) >= max_rows else ""),
                      "-"*60]
            col_widths = [len(h) for h in headers]
            for row in rows:
                for j, val in enumerate(row):
                    if j < len(col_widths):
                        col_widths[j] = max(col_widths[j], len(str(val)))
            header_line = " | ".join(h.ljust(col_widths[i]) for i, h in enumerate(headers))
            output.append(header_line)
            output.append("-"*len(header_line))
            for row in rows:
                padded = [str(row[i]).ljust(col_widths[i]) if i < len(col_widths) else str(row[i]) for i in range(len(row))]
                output.append(" | ".join(padded))
            return "\n".join(output)
    except UnicodeDecodeError:
        return f"Error: Encoding issue – try 'latin-1' or 'cp1252'."
    except Exception as e:
        return f"CSV read error: {e}"

# --- Python Code Executor ---
class PythonCodeExecutor:
    def __init__(self, env_path="/home/shamik/pyShy/bin/activate"):
        self.env_path = env_path
        self.workspace = tempfile.mkdtemp(prefix="agent_ws_")
        self.history = []
        # Detect Windows
        self.is_windows = os.name == 'nt'
        if self.is_windows:
            # Try to locate python in virtual env
            if os.path.exists(env_path):
                env_dir = os.path.dirname(env_path)
                self.python_exe = os.path.join(env_dir, "python.exe")
                if not os.path.exists(self.python_exe):
                    self.python_exe = "python"
            else:
                self.python_exe = "python"
        else:
            self.python_exe = "python3" if not os.path.exists(env_path) else None

    def execute(self, code: str, timeout: int = 30) -> Dict:
        code_hash = hashlib.md5(code.encode()).hexdigest()[:8]
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"exec_{code_hash}_{ts}.py"
        filepath = os.path.join(self.workspace, filename)
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(code)
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            if self.is_windows:
                cmd = [self.python_exe, filepath]
            else:
                if os.path.exists(self.env_path):
                    cmd = ['bash', '-c', f'source {self.env_path} && python {filepath}']
                else:
                    cmd = [self.python_exe, filepath]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                                 cwd=self.workspace, env=env, encoding='utf-8', errors='replace')
            stdout = self._sanitize(res.stdout)
            stderr = self._sanitize(res.stderr)
            record = {'timestamp': datetime.now().isoformat(), 'code': code,
                      'stdout': stdout, 'stderr': stderr,
                      'returncode': res.returncode, 'success': res.returncode == 0}
            self.history.append(record)
            return record
        except subprocess.TimeoutExpired:
            return {'stdout': '', 'stderr': 'Timeout', 'success': False, 'returncode': -1}
        except Exception as e:
            return {'stdout': '', 'stderr': str(e), 'success': False, 'returncode': -1}
        finally:
            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
            except:
                pass

    def _sanitize(self, text):
        if not text:
            return text
        replacements = {'✅':'[OK]','❌':'[ERROR]','⚠️':'[WARN]','🤖':'','•':'*','…':'...',
                        '“':'"','”':'"','‘':"'","’":"'",'–':'-','—':'--','℃':'C','℉':'F'}
        for old, new in replacements.items():
            text = text.replace(old, new)
        return text

    def format_output(self, result):
        parts = []
        if result.get('stdout'):
            parts.append("=== OUTPUT ===\n" + result['stdout'].rstrip())
        if result.get('stderr'):
            parts.append("=== ERRORS ===\n" + result['stderr'].rstrip())
        if not parts:
            parts.append("(No output)")
        if result.get('success'):
            parts.append("\n[OK] Execution successful")
        else:
            parts.append(f"\n[FAILED] Exit code: {result.get('returncode')}")
        return "\n".join(parts)

# Global executor instance
code_executor = PythonCodeExecutor(env_path="/home/shamik/pyShy/bin/activate")

# Weather placeholder
def get_current_weather(city: str) -> str:
    return f"{city}: Sunny, 22°C"
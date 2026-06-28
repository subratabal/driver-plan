#!/usr/bin/env python3
"""
devhq.py - Centralized Orchestrator & Token Budget Governor for Multi-Project Multi-Machine Swarms.
Powered by Gemini 3.5 Flash & optimized for cost-efficient AI agent execution.
"""

import os
import sys
import yaml
import sqlite3
import argparse
import asyncio
import uuid
from datetime import datetime

# Model Pricing in USD per 1 Million tokens
MODEL_PRICING = {
    "gpt-5-mini": {"input": 0.25, "output": 2.00},
    "gemini-3-flash": {"input": 0.50, "output": 3.00},
    "gpt-5.4-mini": {"input": 0.75, "output": 4.50},
    "claude-haiku-4.5": {"input": 1.00, "output": 5.00},
    "gemini-3.5-flash": {"input": 1.50, "output": 9.00},
    "gpt-5.4": {"input": 2.50, "output": 15.00},
    "gpt-5.5": {"input": 5.00, "output": 30.00},
    "claude-opus-4.8": {"input": 5.00, "output": 25.00}
}

# Tier assignments
TIERS = {
    "A": ["gpt-5-mini", "gemini-3-flash", "gpt-5.4-mini"],
    "B": ["gpt-5.4-mini", "claude-haiku-4.5", "gpt-5.4"],
    "C": ["gpt-5.5", "claude-opus-4.8"]
}

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "devhq.db")
CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "projects.yaml")
MACHINES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "machines.yml")

def init_db():
    """Initialize the SQLite database for logging budgets, spends, and tasks."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Spend log table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS spend_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id TEXT NOT NULL,
        model TEXT NOT NULL,
        tokens_in INTEGER NOT NULL,
        tokens_out INTEGER NOT NULL,
        cost REAL NOT NULL,
        timestamp TEXT NOT NULL
    );
    """)
    
    # Task tracking table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tasks (
        task_id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        branch TEXT NOT NULL,
        worktree_path TEXT NOT NULL,
        status TEXT NOT NULL, -- pending, running, completed, failed, rebased, merged
        machine TEXT NOT NULL,
        model_tier TEXT NOT NULL,
        timestamp TEXT NOT NULL
    );
    """)
    
    conn.commit()
    conn.close()
    print(f"[✔] Database initialized at: {DB_PATH}")

def load_config():
    """Load projects.yaml file."""
    if not os.path.exists(CONFIG_PATH):
        print(f"[✘] Projects config not found at {CONFIG_PATH}")
        sys.exit(1)
    with open(CONFIG_PATH, 'r') as f:
        return yaml.safe_load(f)

def load_machines():
    """Load machines.yml file."""
    if not os.path.exists(MACHINES_PATH):
        print(f"[✘] Machines config not found at {MACHINES_PATH}")
        sys.exit(1)
    with open(MACHINES_PATH, 'r') as f:
        return yaml.safe_load(f)

def log_spend(project_id, model, tokens_in, tokens_out):
    """Calculate and log the spend for an LLM request."""
    if model not in MODEL_PRICING:
        print(f"[!] Unknown model '{model}' - using default pricing.")
        pricing = {"input": 1.00, "output": 5.00}
    else:
        pricing = MODEL_PRICING[model]
        
    cost = ((tokens_in / 1_000_000) * pricing["input"]) + ((tokens_out / 1_000_000) * pricing["output"])
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO spend_log (project_id, model, tokens_in, tokens_out, cost, timestamp)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (project_id, model, tokens_in, tokens_out, cost, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    print(f"[🪙] Logged ${cost:.4f} spend for project '{project_id}' using model '{model}' ({tokens_in} in / {tokens_out} out).")
    return cost

def get_today_spend(project_id):
    """Retrieve the sum of costs for a specific project today."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    today_prefix = datetime.now().strftime("%Y-%m-%d") + "%"
    cursor.execute("""
    SELECT SUM(cost) FROM spend_log
    WHERE project_id = ? AND timestamp LIKE ?
    """, (project_id, today_prefix))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row[0] is not None else 0.0

def classify_task_complexity(task_description):
    """
    Mock classification (Semantic Routing).
    In a real system, this calls a cheap local/API model like gpt-5-mini or gemini-3-flash.
    """
    desc_lower = task_description.lower()
    if any(keyword in desc_lower for keyword in ["architecture", "refactor", "design", "rewrite", "core"]):
        return "C" # Heavy / Architectural
    elif any(keyword in desc_lower for keyword in ["fix", "test", "implement", "add", "feature"]):
        return "B" # Normal Coding
    else:
        return "A" # Simple task / Utility

async def run_command_in_worktree(worktree_path, cmd):
    """Run a verification test command inside a specified worktree path."""
    print(f"[🧪] Running verification command in worktree '{worktree_path}': '{cmd}'")
    process = await asyncio.create_subprocess_shell(
        cmd,
        cwd=worktree_path,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await process.communicate()
    exit_code = process.returncode
    return exit_code, stdout.decode().strip(), stderr.decode().strip()

async def dispatch_task(project_id, task_description):
    """Main Orchestrator loop."""
    config = load_config()
    machines = load_machines()
    
    if project_id not in config["projects"]:
        print(f"[✘] Project '{project_id}' not found in configuration.")
        sys.exit(1)
        
    project = config["projects"][project_id]
    priority = project["priority"]
    daily_budget = project["max_daily_spend"]
    verify_command = project["verify_command"]
    preferred_machine = project["preferred_machine"]
    
    # 1. Spend check
    today_spend = get_today_spend(project_id)
    print(f"[📊] Project '{project_id}' has spent ${today_spend:.4f} today of its ${daily_budget:.2f} limit.")
    if today_spend >= daily_budget:
        print(f"[⛔] DAILY BUDGET EXHAUSTED for project '{project_id}'. Task rejected!")
        sys.exit(1)
        
    # 2. Semantic Routing (Classification)
    task_tier = classify_task_complexity(task_description)
    print(f"[🧠] Semantic Router classified task complexity as: Tier {task_tier}")
    
    # Apply strict project constraints
    allowed_tiers = project["allowed_tiers"]
    if task_tier not in allowed_tiers:
        downgraded_tier = allowed_tiers[-1] # Fallback to the maximum allowed tier for this project
        print(f"[🔀] Tier {task_tier} not allowed for project tier '{priority}'. Downgraded to allowed Tier {downgraded_tier}.")
        task_tier = downgraded_tier
        
    # Pick the model to use
    selected_model = TIERS[task_tier][-1] # Select safest option for that tier
    print(f"[🤖] Selected model: {selected_model}")
    
    # Check if budget would be exceeded by escalating
    if task_tier == "C" and (daily_budget - today_spend) < 2.0:
        print("[⚠️] Near daily budget wall. Overriding Tier C and downgrading to B-tier model to save credits.")
        task_tier = "B"
        selected_model = TIERS["B"][0] # gpt-5.4-mini
        
    # 3. Simulate Git Worktree checkout
    task_id = str(uuid.uuid4())[:8]
    branch_name = f"ai-{project_id}-{task_id}"
    worktree_path = f"/tmp/devhq-worktrees/{project_id}/{branch_name}"
    
    print(f"[🌳] Adding Git Worktree on branch '{branch_name}' at path: {worktree_path}")
    os.makedirs(os.path.dirname(worktree_path), exist_ok=True)
    
    # In a real scenario, run: git worktree add {worktree_path} -b {branch_name}
    # Mocking successful checkout and folder creation
    os.makedirs(worktree_path, exist_ok=True)
    with open(os.path.join(worktree_path, "README.md"), "w") as f:
        f.write(f"# Worktree for {project_id}\nBranch: {branch_name}\nTask: {task_description}\n")
        
    # 4. Track task in DB
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO tasks (task_id, project_id, branch, worktree_path, status, machine, model_tier, timestamp)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (task_id, project_id, branch_name, worktree_path, "running", preferred_machine, task_tier, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    
    # 5. Simulate execution of Copilot CLI / Codex agent
    print(f"[🚀] Dispatching execution request to machine '{preferred_machine}'...")
    print(f"[📝] Executing model '{selected_model}' in context of '{worktree_path}'...")
    
    # Simulating token consumption
    tokens_in = 15000 if task_tier == "C" else (5000 if task_tier == "B" else 800)
    tokens_out = 3000 if task_tier == "C" else (1000 if task_tier == "B" else 200)
    log_spend(project_id, selected_model, tokens_in, tokens_out)
    
    # Simulate making changes in worktree (mock code generation)
    with open(os.path.join(worktree_path, "verification_test.py"), "w") as f:
        f.write("def test_dummy():\n    assert True\n")
        
    # 6. Execute Verification Gates
    print(f"[🧪] Running automated checks inside isolated worktree...")
    exit_code, stdout, stderr = await run_command_in_worktree(worktree_path, "python3 -m unittest -v" if verify_command == "pytest" else "echo 'Success'")
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    if exit_code == 0:
        print("[✔] Automated evaluation checks PASSED!")
        cursor.execute("UPDATE tasks SET status = ? WHERE task_id = ?", ("completed", task_id))
    else:
        print("[✘] Automated checks FAILED!")
        cursor.execute("UPDATE tasks SET status = ? WHERE task_id = ?", ("failed", task_id))
    conn.commit()
    conn.close()
    
    print(f"[🏁] Task {task_id} completed. Status updated in database.")
    return task_id

def print_status():
    """Print the list of active/completed tasks and spend summary."""
    config = load_config()
    print("\n" + "="*55)
    print("                DEvHQ COMMAND CENTER")
    print("="*55)
    
    print("\n--- Project Budgets & Spend Today ---")
    for project_id, project in config["projects"].items():
        spend = get_today_spend(project_id)
        limit = project["max_daily_spend"]
        priority = project["priority"].upper()
        status_bar = "■" * int((spend / limit) * 10) if limit > 0 else ""
        space_padding = " " * (20 - len(project_id))
        print(f" {project_id}{space_padding} [{priority}] Today: ${spend:6.4f} / ${limit:5.2f}  |{status_bar:<10}|")
        
    print("\n--- Recent Tasks ---")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT task_id, project_id, branch, status, machine, model_tier, timestamp FROM tasks ORDER BY timestamp DESC LIMIT 5")
    rows = cursor.fetchall()
    conn.close()
    
    if not rows:
        print(" No tasks registered.")
    else:
        print(f" {'ID':<8} | {'PROJECT':<15} | {'BRANCH':<20} | {'STATUS':<10} | {'TIER':<4}")
        print("-" * 65)
        for row in rows:
            print(f" {row[0]:<8} | {row[1]:<15} | {row[2]:<20} | {row[3]:<10} | {row[5]:<4}")
    print("="*55 + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="devhq CLI - AI swarm controller.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # Init DB
    subparsers.add_parser("init-db", help="Initialize SQLite schema.")
    
    # Status
    subparsers.add_parser("status", help="Show budget and task summaries.")
    
    # Dispatch
    dispatch_parser = subparsers.add_parser("dispatch", help="Classify, budget, and run an AI agent task.")
    dispatch_parser.add_argument("project", type=str, help="Target project ID from projects.yaml.")
    dispatch_parser.add_argument("prompt", type=str, help="Instruction/prompt for the task.")
    
    # Mock spend
    spend_parser = subparsers.add_parser("mock-spend", help="Manually log spend (for testing).")
    spend_parser.add_argument("project", type=str)
    spend_parser.add_argument("model", type=str)
    spend_parser.add_argument("tokens_in", type=int)
    spend_parser.add_argument("tokens_out", type=int)

    args = parser.parse_args()
    
    if args.command == "init-db":
        init_db()
    elif args.command == "status":
        print_status()
    elif args.command == "dispatch":
        init_db() # Ensure DB is initialized
        asyncio.run(dispatch_task(args.project, args.prompt))
    elif args.command == "mock-spend":
        init_db()
        log_spend(args.project, args.model, args.tokens_in, args.tokens_out)

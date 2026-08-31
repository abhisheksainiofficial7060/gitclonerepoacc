#!/usr/bin/env python3
import os
import sys
import yaml
import subprocess
from pathlib import Path
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed

def clone_repo(repo_name, base_url, destination_folder):
    """Clone a single repository."""
    git_url = f"{base_url}/{repo_name}.git"
    repo_path = os.path.join(destination_folder, repo_name)
    
    # Skip if already cloned
    if os.path.exists(repo_path):
        return repo_name, True, "Already exists (skipped)"
    
    try:
        result = subprocess.run(
            ["git", "clone", git_url, repo_path],
            capture_output=True,
            text=True,
            timeout=300
        )
        
        if result.returncode == 0:
            return repo_name, True, None
        else:
            return repo_name, False, result.stderr.strip()
    except subprocess.TimeoutExpired:
        return repo_name, False, "Timeout (5 min exceeded)"
    except Exception as e:
        return repo_name, False, str(e)

def main():
    parser = argparse.ArgumentParser(description="Clone all repositories from YAML config")
    parser.add_argument(
        "--yaml",
        required=True,
        help="Path to YAML file containing repository names"
    )
    parser.add_argument(
        "--dest",
        required=True,
        help="Destination folder to clone repositories into"
    )
    parser.add_argument(
        "--base-url",
        default="https://gitcontractors.autodesk.com/LocalizationProjects",
        help="Base Git URL (default: https://gitcontractors.autodesk.com/LocalizationProjects)"
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=5,
        help="Number of parallel clone operations (default: 5)"
    )
    parser.add_argument(
        "--active-only",
        action="store_true",
        help="Only clone repositories with status: Active"
    )
    
    args = parser.parse_args()
    
    # Clamp threads to safe range
    args.threads = max(1, min(args.threads, 20))
    
    # Validate YAML file exists
    if not os.path.exists(args.yaml):
        print(f"❌ YAML file not found: {args.yaml}")
        sys.exit(1)
    
    # Create destination folder if it doesn't exist
    Path(args.dest).mkdir(parents=True, exist_ok=True)
    
    # Parse YAML file
    try:
        with open(args.yaml, 'r') as f:
            repos_data = yaml.safe_load(f)
    except Exception as e:
        print(f"❌ Error reading YAML file: {e}")
        sys.exit(1)
    
    # Handle both formats: top-level list OR dict with 'repos' key
    if isinstance(repos_data, dict):
        items = repos_data.get('repos', [])
    elif isinstance(repos_data, list):
        items = repos_data
    else:
        items = []
    
    # Extract unique repository names
    seen = set()
    repo_names = []
    skipped_duplicates = 0

    for item in items:
        if not isinstance(item, dict) or 'name' not in item:
            continue
        
        name = item['name'].strip()
        if not name:
            continue
        
        # Active-only filter
        if args.active_only:
            status = item.get('status', '').strip().lower()
            if status != 'active':
                continue
        
        if name in seen:
            skipped_duplicates += 1
            continue
        
        seen.add(name)
        repo_names.append(name)
    
    repo_names = sorted(repo_names)
    
    if not repo_names:
        print("❌ No repositories found in YAML file")
        sys.exit(1)
    
    print(f"✓ Found {len(repo_names)} repositories to clone")
    if skipped_duplicates:
        print(f"⚠ Skipped {skipped_duplicates} duplicate(s)")
    if args.active_only:
        print(f"ℹ Active-only filter applied")
    print(f"\nDestination : {os.path.abspath(args.dest)}")
    print(f"Base URL    : {args.base_url}")
    print(f"Threads     : {args.threads}")
    print("\n" + "=" * 60)
    
    success_count = 0
    skipped_count = 0
    fail_count = 0
    results = []
    
    # Clone repositories with threading
    with ThreadPoolExecutor(max_workers=args.threads) as executor:
        futures = {
            executor.submit(clone_repo, name, args.base_url, args.dest): name
            for name in repo_names
        }
        
        completed = 0
        for future in as_completed(futures):
            completed += 1
            repo_name, success, message = future.result()
            results.append((repo_name, success, message))
            
            if success and message and "skipped" in message.lower():
                print(f"[{completed}/{len(repo_names)}] ⏭ {repo_name} — {message}")
                skipped_count += 1
            elif success:
                print(f"[{completed}/{len(repo_names)}] ✓ {repo_name}")
                success_count += 1
            else:
                print(f"[{completed}/{len(repo_names)}] ✗ {repo_name} — {message}")
                fail_count += 1
    
    # Print summary
    print("\n" + "=" * 60)
    print("📊 CLONE SUMMARY")
    print("=" * 60)
    print(f"✓ Cloned    : {success_count}")
    print(f"⏭ Skipped   : {skipped_count}")
    print(f"✗ Failed    : {fail_count}")
    print(f"📦 Total     : {len(repo_names)}")
    
    if fail_count > 0:
        print("\n❌ Failed repositories:")
        for repo_name, success, message in sorted(results):
            if not success:
                print(f"  - {repo_name}: {message}")
    
    sys.exit(0 if fail_count == 0 else 1)

if __name__ == "__main__":
    main()
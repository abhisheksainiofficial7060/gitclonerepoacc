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
            return repo_name, False, result.stderr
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
        "--threads",
        type=int,
        default=5,
        help="Number of parallel clone operations (default: 5)"
    )
    
    args = parser.parse_args()
    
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
    
    # Extract unique repository names
    repo_names = set()
    if isinstance(repos_data, list):
        for item in repos_data:
            if isinstance(item, dict) and 'name' in item:
                repo_names.add(item['name'])
    
    repo_names = sorted(list(repo_names))
    
    if not repo_names:
        print("❌ No repositories found in YAML file")
        sys.exit(1)
    
    print(f"✓ Found {len(repo_names)} repositories to clone\n")
    print(f"Destination: {os.path.abspath(args.dest)}")
    print(f"Using {args.threads} parallel threads\n")
    print("=" * 60)
    
    base_url = "https://gitcontractors.autodesk.com/LocalizationProjects"
    success_count = 0
    fail_count = 0
    results = []
    
    # Clone repositories with threading
    with ThreadPoolExecutor(max_workers=args.threads) as executor:
        futures = {
            executor.submit(clone_repo, name, base_url, args.dest): name 
            for name in repo_names
        }
        
        completed = 0
        for future in as_completed(futures):
            completed += 1
            repo_name, success, error = future.result()
            results.append((repo_name, success, error))
            
            if success:
                print(f"[{completed}/{len(repo_names)}] ✓ {repo_name}")
                success_count += 1
            else:
                print(f"[{completed}/{len(repo_names)}] ✗ {repo_name} - {error}")
                fail_count += 1
    
    # Print summary
    print("\n" + "=" * 60)
    print("📊 CLONE SUMMARY")
    print("=" * 60)
    print(f"✓ Successful: {success_count}")
    print(f"✗ Failed: {fail_count}")
    print(f"📦 Total: {len(repo_names)}")
    
    if fail_count > 0:
        print("\nFailed repositories:")
        for repo_name, success, error in results:
            if not success:
                print(f"  - {repo_name}")
    
    sys.exit(0 if fail_count == 0 else 1)

if __name__ == "__main__":
    main()

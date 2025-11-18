#!/usr/bin/env python3
"""
Interactive C Function Finder - Search for function definitions in C files
"""

import os
import re
import sys
from pathlib import Path
from collections import defaultdict

class CFunctionFinder:
    def __init__(self):
        self.results = []
        self.current_directory = None
        
    def find_functions(self, directory, function_name=None):
        """Search for C function definitions in all .c files."""
        self.results = []
        self.current_directory = directory
        
        # Pattern to match C function definitions
        function_pattern = re.compile(
            r'^([a-zA-Z_][a-zA-Z0-9_\s\*]*?)\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\([^)]*\)\s*\{',
            re.MULTILINE
        )
        
        # Walk through directory
        for root, dirs, files in os.walk(directory):
            c_files = [f for f in files if f.endswith('.c')]
            
            for filename in c_files:
                filepath = os.path.join(root, filename)
                
                try:
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                        
                        for match in function_pattern.finditer(content):
                            return_type = match.group(1).strip()
                            func_name = match.group(2).strip()
                            
                            if function_name and func_name != function_name:
                                continue
                            
                            line_num = content[:match.start()].count('\n') + 1
                            rel_path = os.path.relpath(filepath, directory)
                            
                            self.results.append({
                                'function': func_name,
                                'return_type': return_type,
                                'file': filename,
                                'path': rel_path,
                                'full_path': filepath,
                                'line': line_num
                            })
                            
                except Exception as e:
                    print(f"⚠️  Error reading {filepath}: {e}")
        
        return self.results
    
    def display_results(self, results=None):
        """Display search results."""
        if results is None:
            results = self.results
            
        if not results:
            print("\n❌ No functions found.\n")
            return
        
        print(f"\n✅ Found {len(results)} function(s):\n")
        print("=" * 90)
        
        for idx, result in enumerate(results, 1):
            print(f"\n{idx}. 🔹 {result['function']}()")
            print(f"   Return Type: {result['return_type']}")
            print(f"   File: {result['file']}")
            print(f"   Location: {result['path']}")
            print(f"   Line: {result['line']}")
        
        print("\n" + "=" * 90 + "\n")
    
    def display_by_file(self):
        """Group and display functions by file."""
        if not self.results:
            print("\n❌ No results to display.\n")
            return
        
        by_file = defaultdict(list)
        for result in self.results:
            by_file[result['file']].append(result)
        
        print(f"\n📁 Functions grouped by file ({len(by_file)} files):\n")
        print("=" * 90)
        
        for filename in sorted(by_file.keys()):
            funcs = by_file[filename]
            print(f"\n📄 {filename} ({len(funcs)} functions):")
            print(f"   Path: {funcs[0]['path']}")
            print(f"   Functions: ", end="")
            print(", ".join([f['function']+"()" for f in funcs]))
        
        print("\n" + "=" * 90 + "\n")
    
    def search_by_name(self, pattern):
        """Search for functions matching a pattern."""
        if not self.results:
            print("\n❌ No results loaded. Please scan a directory first.\n")
            return []
        
        matches = [r for r in self.results if re.search(pattern, r['function'], re.IGNORECASE)]
        return matches
    
    def export_results(self, filename):
        """Export results to a file."""
        if not self.results:
            print("\n❌ No results to export.\n")
            return
        
        try:
            with open(filename, 'w') as f:
                f.write(f"C Function Search Results\n")
                f.write(f"Directory: {self.current_directory}\n")
                f.write(f"Total Functions Found: {len(self.results)}\n")
                f.write("=" * 90 + "\n\n")
                
                for idx, result in enumerate(self.results, 1):
                    f.write(f"{idx}. {result['function']}()\n")
                    f.write(f"   Return Type: {result['return_type']}\n")
                    f.write(f"   File: {result['file']}\n")
                    f.write(f"   Location: {result['path']}\n")
                    f.write(f"   Line: {result['line']}\n")
                    f.write(f"   Full Path: {result['full_path']}\n\n")
            
            print(f"\n✅ Results exported to: {filename}\n")
        except Exception as e:
            print(f"\n❌ Error exporting results: {e}\n")

def print_menu():
    """Display interactive menu."""
    print("\n" + "=" * 90)
    print("🔍 INTERACTIVE C FUNCTION FINDER")
    print("=" * 90)
    print("\n📋 Menu Options:")
    print("  1. 🔎 Scan directory for all functions")
    print("  2. 🎯 Search for specific function by name")
    print("  3. 📋 Display all results")
    print("  4. 📁 Display results grouped by file")
    print("  5. 🔍 Filter current results by pattern")
    print("  6. 💾 Export results to file")
    print("  7. 📊 Show statistics")
    print("  8. ❌ Exit")
    print("=" * 90)

def show_statistics(finder):
    """Show statistics about found functions."""
    if not finder.results:
        print("\n❌ No results to analyze.\n")
        return
    
    by_file = defaultdict(int)
    by_return_type = defaultdict(int)
    
    for result in finder.results:
        by_file[result['file']] += 1
        by_return_type[result['return_type']] += 1
    
    print("\n📊 Statistics:")
    print("=" * 90)
    print(f"Total Functions: {len(finder.results)}")
    print(f"Total Files: {len(by_file)}")
    print(f"\n📄 Top 5 Files by Function Count:")
    for filename, count in sorted(by_file.items(), key=lambda x: x[1], reverse=True)[:5]:
        print(f"   {filename}: {count} functions")
    
    print(f"\n🔤 Functions by Return Type:")
    for ret_type, count in sorted(by_return_type.items(), key=lambda x: x[1], reverse=True):
        print(f"   {ret_type}: {count} functions")
    print("=" * 90 + "\n")

def main():
    """Main interactive loop."""
    finder = CFunctionFinder()
    
    print("\n🎉 Welcome to Interactive C Function Finder!\n")
    
    while True:
        print_menu()
        choice = input("\n👉 Enter your choice (1-8): ").strip()
        
        if choice == '1':
            directory = input("\n📂 Enter directory path to scan: ").strip()
            if not os.path.isdir(directory):
                print(f"\n❌ Error: '{directory}' is not a valid directory.\n")
                continue
            
            print(f"\n🔄 Scanning {directory}...")
            results = finder.find_functions(directory)
            print(f"✅ Scan complete! Found {len(results)} functions.")
            
        elif choice == '2':
            directory = input("\n📂 Enter directory path to scan: ").strip()
            if not os.path.isdir(directory):
                print(f"\n❌ Error: '{directory}' is not a valid directory.\n")
                continue
            
            func_name = input("🎯 Enter function name to search: ").strip()
            print(f"\n🔄 Searching for '{func_name}' in {directory}...")
            results = finder.find_functions(directory, func_name)
            finder.display_results()
            
        elif choice == '3':
            finder.display_results()
            
        elif choice == '4':
            finder.display_by_file()
            
        elif choice == '5':
            pattern = input("\n🔍 Enter search pattern (regex): ").strip()
            matches = finder.search_by_name(pattern)
            print(f"\n✅ Found {len(matches)} matching functions:")
            finder.display_results(matches)
            
        elif choice == '6':
            filename = input("\n💾 Enter output filename: ").strip()
            if not filename:
                filename = "function_results.txt"
            finder.export_results(filename)
            
        elif choice == '7':
            show_statistics(finder)
            
        elif choice == '8':
            print("\n👋 Thank you for using C Function Finder! Goodbye!\n")
            break
            
        else:
            print("\n❌ Invalid choice. Please enter a number between 1-8.\n")
        
        input("\n⏎ Press Enter to continue...")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Interrupted by user. Goodbye!\n")
        sys.exit(0)
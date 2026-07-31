import json
import os
import re

transcript_path = r'C:\Users\Paraj\.gemini\antigravity-ide\brain\fe3e7c64-9701-458e-b439-d839c9c9c20e\.system_generated\logs\transcript_full.jsonl'

dashboard_content = None
trip_detail_content = None

with open(transcript_path, 'r', encoding='utf-8') as f:
    for line in f:
        try:
            data = json.loads(line)
        except:
            continue
            
        if 'tool_calls' in data:
            for tc in data['tool_calls']:
                # Look for file write or replace operations
                if tc['name'] in ['write_to_file', 'replace_file_content', 'multi_replace_file_content']:
                    args = tc.get('arguments', {})
                    if not args:
                        continue
                        
                    target_file = args.get('TargetFile', '')
                    if 'dashboard.html' in target_file:
                        if tc['name'] == 'write_to_file':
                            dashboard_content = args.get('CodeContent', dashboard_content)
                    elif 'trip_detail.html' in target_file:
                        if tc['name'] == 'write_to_file':
                            trip_detail_content = args.get('CodeContent', trip_detail_content)
        
        # Also check if I outputted the file completely in a view_file response
        if data.get('source') == 'SYSTEM' and data.get('type') == 'TOOL_RESPONSE':
            if 'view_file' in line or 'run_command' in line:
                pass # This gets complicated to parse reliably
                
print(f'Dashboard replaced: {dashboard_content is not None}')
print(f'Trip detail replaced: {trip_detail_content is not None}')

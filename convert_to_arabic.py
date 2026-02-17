#!/usr/bin/env python3
"""
Script to convert bilingual Django templates to Arabic-only.
Removes {% if LANGUAGE_CODE == 'ar' %}...{% else %}...{% endif %} conditionals,
keeping only the Arabic content.
"""

import re
import sys
from pathlib import Path

def convert_template(content):
    """Convert bilingual template content to Arabic-only."""

    # Pattern 1: {% if LANGUAGE_CODE == "ar" %}ARABIC{% else %}ENGLISH{% endif %}
    pattern1 = r'{%\s*if\s+LANGUAGE_CODE\s*==\s*["\']ar["\']\s*%}(.*?){%\s*else\s*%}(.*?){%\s*endif\s*%}'

    # Pattern 2: {% if LANGUAGE_CODE == 'ar' %}ARABIC{% else %}ENGLISH{% endif %}
    pattern2 = r"{%\s*if\s+LANGUAGE_CODE\s*==\s*['\"]ar['\"]\s*%}(.*?){%\s*else\s*%}(.*?){%\s*endif\s*%}"

    # Replace with Arabic content only
    content = re.sub(pattern1, r'\1', content, flags=re.DOTALL)
    content = re.sub(pattern2, r'\1', content, flags=re.DOTALL)

    # Remove {% get_current_language as LANGUAGE_CODE %} if it exists
    content = re.sub(r'{%\s*get_current_language\s+as\s+LANGUAGE_CODE\s*%}\n?', '', content)

    # Set HTML to lang="ar" dir="rtl" if it has lang/dir attributes
    content = re.sub(r'<html[^>]*lang="\{\{\s*LANGUAGE_CODE\s*\}\}"[^>]*>', '<html lang="ar" dir="rtl">', content)
    content = re.sub(r'dir="{%\s*if\s+LANGUAGE_CODE\s*==\s*["\']ar["\']\s*%}rtl{%\s*else\s*%}ltr{%\s*endif\s*%}"', 'dir="rtl"', content)

    return content

def process_file(file_path):
    """Process a single template file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            original_content = f.read()

        # Check if file has LANGUAGE_CODE conditionals
        if 'LANGUAGE_CODE' not in original_content:
            return False

        converted_content = convert_template(original_content)

        # Only write if content changed
        if converted_content != original_content:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(converted_content)
            return True

        return False
    except Exception as e:
        print(f"Error processing {file_path}: {e}")
        return False

def main():
    """Main function to process all templates."""
    templates_dir = Path('templates')

    if not templates_dir.exists():
        print("Error: templates directory not found")
        sys.exit(1)

    # Find all HTML templates
    template_files = list(templates_dir.rglob('*.html'))

    # Exclude already converted files
    exclude_files = {
        'templates/base/base.html',
        'templates/components/navigation.html',
        'templates/admin/index.html',
        'templates/registration/login.html',
    }

    template_files = [f for f in template_files if str(f) not in exclude_files]

    converted_count = 0
    for template_file in template_files:
        if process_file(template_file):
            print(f"✓ Converted: {template_file}")
            converted_count += 1

    print(f"\nTotal templates converted: {converted_count}")

if __name__ == '__main__':
    main()

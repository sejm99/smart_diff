import sys
import difflib
import argparse
import io
import re

def get_tokens_with_columns(line, tolerance_decimals=5):
    """
    Parses a line and returns a list of tokens.
    Each token is a tuple: (normalized_string, original_string, start_column)
    start_column is 1-based.
    """
    tokens = []
    for match in re.finditer(r'\S+', line):
        original_token = match.group()
        start_col = match.start() + 1 # 1-based column
        
        clean_token = original_token
        # Handle numbers with commas (e.g., 1,000,000.50 -> 1000000.50)
        if ',' in original_token:
            temp = original_token.replace(',', '')
            if temp.replace('.', '', 1).replace('-', '', 1).isdigit():
                clean_token = temp
                
        try:
            val = float(clean_token)
            # Add 0.0 to normalize -0.0 to 0.0
            val = val + 0.0 
            norm_token = "{0:.{1}f}".format(val, tolerance_decimals)
        except ValueError:
            norm_token = original_token
            
        tokens.append((norm_token, original_token, start_col))
    return tokens

def canonicalize_line(line, tolerance_decimals=5):
    """
    Returns a normalized string for the entire line to be used in fast line-by-line comparison.
    """
    tokens = get_tokens_with_columns(line, tolerance_decimals)
    return " ".join([t[0] for t in tokens])

def read_file_lines(filepath):
    # Try multiple encodings sequentially to read the file
    encodings = ['utf-8', 'cp949', 'euc-kr', 'latin-1']
    for enc in encodings:
        try:
            with io.open(filepath, 'r', encoding=enc) as f:
                return f.readlines()
        except UnicodeDecodeError:
            continue
        except Exception:
            continue
            
    # If all encodings fail, force read by replacing problematic characters with a replacement character
    with io.open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        return f.readlines()

def main():
    parser = argparse.ArgumentParser(description="Smart diff tool that ignores whitespace and floating point errors for files with mixed text and numbers.")
    parser.add_argument("file1", help="First file to compare")
    parser.add_argument("file2", help="Second file to compare")
    parser.add_argument("--decimals", type=int, default=5, help="Number of decimal places to match for floats (default: 5)")
    
    args = parser.parse_args()

    try:
        lines1 = read_file_lines(args.file1)
        lines2 = read_file_lines(args.file2)
    except Exception as e:
        print("Error reading files: {0}".format(e))
        sys.exit(1)

    # Convert original lines to normalized strings for quick line comparison
    canon1 = [canonicalize_line(l, args.decimals) for l in lines1]
    canon2 = [canonicalize_line(l, args.decimals) for l in lines2]

    # Compare normalized lines
    matcher = difflib.SequenceMatcher(None, canon1, canon2)
    
    has_diff = False
    
    # Iterate through the changes
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            continue
            
        has_diff = True
        
        if tag == 'replace':
            # Compare differences within the replaced block line by line
            max_lines = max(i2 - i1, j2 - j1)
            for offset in range(max_lines):
                idx1 = i1 + offset
                idx2 = j1 + offset
                
                if idx1 < i2 and idx2 < j2:
                    # Line exists in both files, let's find the exact token that differs
                    tokens1 = get_tokens_with_columns(lines1[idx1], args.decimals)
                    tokens2 = get_tokens_with_columns(lines2[idx2], args.decimals)
                    
                    tok_matcher = difflib.SequenceMatcher(None, [t[0] for t in tokens1], [t[0] for t in tokens2])
                    
                    for t_tag, ti1, ti2, tj1, tj2 in tok_matcher.get_opcodes():
                        if t_tag != 'equal':
                            print("Difference found at Line {0}:".format(idx1 + 1))
                            
                            # File 1 column
                            if ti1 < len(tokens1):
                                t1 = tokens1[ti1]
                                print("  File 1 ({0}): Line {1}, Column {2} (Value: '{3}')".format(args.file1, idx1 + 1, t1[2], t1[1]))
                            else:
                                print("  File 1 ({0}): Line {1} (Token missing/deleted)".format(args.file1, idx1 + 1))
                                
                            # File 2 column
                            if tj1 < len(tokens2):
                                t2 = tokens2[tj1]
                                print("  File 2 ({0}): Line {1}, Column {2} (Value: '{3}')".format(args.file2, idx2 + 1, t2[2], t2[1]))
                            else:
                                print("  File 2 ({0}): Line {1} (Token missing/deleted)".format(args.file2, idx2 + 1))
                            print("-" * 50)
                            
                elif idx1 < i2:
                    print("Extra line in File 1 ({0}): Line {1}".format(args.file1, idx1 + 1))
                    print("-" * 50)
                elif idx2 < j2:
                    print("Extra line in File 2 ({0}): Line {1}".format(args.file2, idx2 + 1))
                    print("-" * 50)
                    
        elif tag == 'delete':
            for idx1 in range(i1, i2):
                print("Line deleted in File 1 ({0}): Line {1}".format(args.file1, idx1 + 1))
                print("-" * 50)
        elif tag == 'insert':
            for idx2 in range(j1, j2):
                print("Line inserted in File 2 ({0}): Line {1}".format(args.file2, idx2 + 1))
                print("-" * 50)

    if not has_diff:
        print("The files are identical. (Ignoring whitespace and specified decimal errors)")

if __name__ == "__main__":
    main()

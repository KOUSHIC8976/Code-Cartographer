import ast
import os

class PythonParser:
    def parse_dir(self, directory, db_instance):
        print(f"Scanning {directory}...")
        
        file_map = {} 

        
        for root, dirs, files in os.walk(directory):
            
            folder_path = root.replace("\\", "/")
            folder_name = os.path.basename(folder_path) if os.path.basename(folder_path) else "Root"
            
            db_instance.add_folder(folder_path, folder_name)
            
            for file in files:
                if file.endswith(".py"):
                    full_path = os.path.join(root, file).replace("\\", "/")
                    file_map[file] = full_path
                    
                    
                    db_instance.add_file(file, full_path, folder_path)

        
        for filename, full_path in file_map.items():
            try:
                with open(full_path, "r", encoding="utf-8") as f:
                    code = f.read()
                
                tree = ast.parse(code)

                for node in ast.walk(tree):
                    if isinstance(node, ast.FunctionDef):
                        db_instance.add_function(node.name, full_path, node.name)

           
                for node in ast.walk(tree):
                    target_name = None
                    if isinstance(node, ast.Import):
                        for n in node.names: target_name = n.name
                    elif isinstance(node, ast.ImportFrom):
                        target_name = node.module

                    if target_name:
                        
                        potential_file = f"{target_name.split('.')[-1]}.py"
                        
                        if potential_file in file_map:
                            target_path = file_map[potential_file]
                            if target_path != full_path:
                                db_instance.add_import_edge(full_path, target_path)

            except Exception as e:
                print(f"Parser Error {filename}: {e}")
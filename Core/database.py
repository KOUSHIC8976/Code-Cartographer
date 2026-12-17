from neo4j import GraphDatabase
import json

class GraphDB:
    def __init__(self, uri="bolt://localhost:7687", user="neo4j", password="password"):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def clear_database(self):
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")

    def add_folder(self, folder_path, folder_name):
        with self.driver.session() as session:
            session.run("MERGE (f:Folder {id: $path}) SET f.name = $name", path=folder_path, name=folder_name)

    def add_file(self, filename, filepath, parent_folder):
        with self.driver.session() as session:
            session.run("""
                MERGE (file:File {path: $path}) 
                SET file.name = $name
                WITH file
                MERGE (folder:Folder {id: $parent})
                MERGE (file)-[:LOCATED_IN]->(folder)
            """, path=filepath, name=filename, parent=parent_folder)

    def add_function(self, func_name, file_path, code_content):
        with self.driver.session() as session:
            session.run("""
                MATCH (f:File {path: $path})
                MERGE (fn:Function {name: $func_name, path: $path})
                SET fn.code = $code
                MERGE (f)-[:DEFINES]->(fn)
            """, path=file_path, func_name=func_name, code=code_content)

    def add_import_edge(self, source_path, target_path):
        with self.driver.session() as session:
            session.run("""
                MATCH (a:File {path: $src})
                MATCH (b:File {path: $tgt})
                MERGE (a)-[:IMPORTS]->(b)
            """, src=source_path, tgt=target_path)

    
    def add_cluster(self, cluster_id, cluster_name, cluster_desc, function_names):
        with self.driver.session() as session:
            session.run("""
                MERGE (c:Cluster {id: $cid})
                SET c.name = $cname, c.desc = $cdesc
                WITH c
                UNWIND $funcs as fname
                MATCH (fn:Function {name: fname})
                MERGE (fn)-[:BELONGS_TO]->(c)
            """, cid=cluster_id, cname=cluster_name, cdesc=cluster_desc, funcs=function_names)

    def get_all_functions(self):
        with self.driver.session() as session:
            result = session.run("MATCH (fn:Function) RETURN fn.name, fn.code")
            return [{"name": r["fn.name"], "code": r["fn.code"]} for r in result]

    
    def get_graph_json(self):
        elements = []
        with self.driver.session() as session:
           
            result = session.run("MATCH (d:Folder) RETURN d.id, d.name")
            for r in result:
                elements.append({"data": { "id": r["d.id"], "label": r["d.name"], "type": "Folder", "color": "#333" }})

           
            result = session.run("""
                MATCH (f:File)-[:LOCATED_IN]->(d:Folder)
                OPTIONAL MATCH (f)-[:DEFINES]->(fn:Function)
                OPTIONAL MATCH (f)-[:IMPORTS]->(outgoing)
                OPTIONAL MATCH (incoming)-[:IMPORTS]->(f)
                RETURN f.path, f.name, d.id as parent_id, 
                       collect(DISTINCT fn.name) as funcs,
                       count(DISTINCT outgoing) as out_degree,
                       count(DISTINCT incoming) as in_degree
            """)
            
            for r in result:
              
                funcs = r["funcs"]
                tooltip = "\n".join(funcs[:10])
                if len(funcs) > 10: tooltip += f"\n...and {len(funcs)-10} more"
                
              
                in_d = r["in_degree"]
                out_d = r["out_degree"]
                role = "Component"
                theory_text = "Standard logic component."
                
                if in_d == 0 and out_d > 0:
                    role = "Entry Point"
                    theory_text = "This file orchestrates logic but is not imported by others. Likely a script or main controller."
                elif in_d > 3 and out_d == 0:
                    role = "Core Utility"
                    theory_text = "Heavily relied upon by the system but has no dependencies. Highly stable foundation."
                elif in_d > 2 and out_d > 2:
                    role = "Hub / Nexus"
                    theory_text = "Central traffic controller. High coupling (imports many, is imported by many)."
                elif "test" in r["f.name"]:
                    role = "Test Suite"
                    theory_text = "Quality assurance module."

                elements.append({
                    "data": { 
                        "id": r["f.path"], 
                        "label": r["f.name"], 
                        "parent": r["parent_id"],
                        "type": "File",
                        "color": "#0074D9",
                        "tooltip": tooltip,
                        "theory_role": role,
                        "theory_desc": theory_text,
                        "stats": f"Imports: {out_d} | Used By: {in_d}"
                    }
                })

            
            result = session.run("MATCH (c:Cluster) RETURN c.id, c.name, c.desc")
            for r in result:
                elements.append({
                    "data": { 
                        "id": f"cluster_{r['c.id']}", 
                        "label": r["c.name"], 
                        "type": "Cluster", 
                        "color": "#FF851B",
                        "tooltip": "AI Semantic Group",
                        "desc": r["c.desc"]
                    }
                })

           
            result = session.run("MATCH (a:File)-[r:IMPORTS]->(b:File) RETURN a.path, b.path")
            for r in result:
                elements.append({"data": { "source": r["a.path"], "target": r["b.path"], "label": "imports", "style": "dashed" }})
            
           
            result = session.run("""
                MATCH (fn:Function)-[:BELONGS_TO]->(c:Cluster)
                MATCH (f:File)-[:DEFINES]->(fn)
                RETURN DISTINCT f.path, c.id
            """)
            for r in result:
                elements.append({"data": { "source": r["f.path"], "target": f"cluster_{r['c.id']}", "label": "belongs", "style": "solid" }})
                
        return elements
from sentence_transformers import SentenceTransformer
from sklearn.cluster import KMeans
import google.generativeai as genai
import os

class AIEngine:
    def __init__(self, db_instance):
        self.db = db_instance
        self.model = None

    def load_model(self):
        if not self.model:
            print("Loading CodeBERT model...")
            self.model = SentenceTransformer("all-MiniLM-L6-v2")

    def run_clustering(self, api_key=None, provider="gemini"):
        functions = self.db.get_all_functions()
        if not functions: return "No functions found."

      
        self.load_model()
        func_names = [f["name"] for f in functions]
        if not func_names: return "No function names extracted."
        embeddings = self.model.encode(func_names)

     
        n_clusters = min(5, len(functions))
        kmeans = KMeans(n_clusters=n_clusters, n_init=10, random_state=42)
        kmeans.fit(embeddings)
        labels = kmeans.labels_

        clusters = {}
        for func, label in zip(functions, labels):
            lbl = int(label)
            if lbl not in clusters: clusters[lbl] = []
            clusters[lbl].append(func["name"])

   
        cluster_info = {}
        if api_key:
            cluster_info = self.generate_multibriefing(clusters, api_key)
        else:
            
            for k in clusters:
                cluster_info[k] = {"title": f"Cluster {k}", "desc": "No AI analysis performed."}

       
        for cid, func_list in clusters.items():
            info = cluster_info.get(cid, {"title": f"Cluster {cid}", "desc": "Analysis failed."})
            self.db.add_cluster(cid, info["title"], info["desc"], func_list)

        return f"Generated Multibriefings for {len(clusters)} clusters."

    def generate_multibriefing(self, clusters, api_key):
        print("Asking AI for Multibriefings...")
        summary = ""
        for cid, funcs in clusters.items():
            summary += f"Group {cid}: {', '.join(funcs[:15])}\n"

       
        prompt = f"""
        You are a Senior Software Architect. Analyze these functional groups from a Python codebase.
        For each group, provide:
        1. A professional technical Title (2-4 words).
        2. A "Multibriefing" (1-2 sentences explaining the architectural purpose of this group).

        Return strictly in this format one per line:
        ID | Title | Multibriefing

        Data:
        {summary}
        """

        try:
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel('gemini-2.0-flash')
            response = model.generate_content(prompt)
            text = response.text
            
            
            results = {}
            for line in text.split("\n"):
                if "|" in line:
                    parts = line.split("|")
                    if len(parts) >= 3:
                        try:
                         
                            cid_raw = parts[0].lower().replace("group", "").strip()
                            cid = int(cid_raw)
                            title = parts[1].strip().replace("*", "") # Remove bolding
                            desc = parts[2].strip()
                            results[cid] = {"title": title, "desc": desc}
                        except: continue
            return results
                
        except Exception as e:
            print(f"AI Error: {e}")
            return {}
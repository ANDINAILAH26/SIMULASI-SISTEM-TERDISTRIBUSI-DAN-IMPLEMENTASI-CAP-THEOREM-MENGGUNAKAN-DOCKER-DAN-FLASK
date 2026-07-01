from flask import Flask, request, jsonify, render_template
import os
import requests

app = Flask(__name__)

# Mengambil konfigurasi dari Environment Variables Docker
NODE_NAME = os.getenv("NODE_NAME", "Unknown_Node")
OTHER_NODES = os.getenv("OTHER_NODES", "").split(",") # Contoh: "node_b,node_c"
SYSTEM_MODE = os.getenv("SYSTEM_MODE", "CP") # "CP" atau "AP"

# Database lokal sederhana di dalam memori kontainer
db = {"data": "Data_Awal"}

@app.route('/')
def index():
    return render_template('index.html', node_name=NODE_NAME, mode=SYSTEM_MODE, current_data=db["data"])

@app.route('/read', methods=['GET'])
def read_data():
    return jsonify({"node": NODE_NAME, "data": db["data"], "status": "Success"})

@app.route('/write', methods=['POST'])
def write_data():
    new_val = request.json.get("value")
    
    if SYSTEM_MODE == "CP":
        # Jalur CP: Cek dulu apakah semua node lain bisa dihubungi
        accessible_nodes = []
        for node in OTHER_NODES:
            if not node: continue
            try:
                # Timeout cepat untuk simulasi gangguan jaringan
                res = requests.get(f"http://{node}:5000/read", timeout=1.5)
                if res.status_code == 200:
                    accessible_nodes.append(node)
            except:
                pass
        
        # Jika ada node yang mati/terpisah, tolak penulisan demi konsistensi
        expected_replicas = len([n for n in OTHER_NODES if n])
        if len(accessible_nodes) < expected_replicas:
            return jsonify({
                "status": "Error", 
                "message": f"[CP Mode] Gagal menulis! Jaringan terfragmentasi. Replikasi penuh gagal."
            }), 500

        # Jika aman, update diri sendiri dan replikasi ke yang lain
        db["data"] = new_val
        for node in accessible_nodes:
            requests.post(f"http://{node}:5000/replicate", json={"value": new_val})
        return jsonify({"status": "Success", "message": f"Data berhasil ditulis secara konsisten ke seluruh cluster."})

    elif SYSTEM_MODE == "AP":
        # Jalur AP: Tulis langsung ke lokal agar sistem tetap Available
        db["data"] = new_val
        
        # Coba replikasi ke node lain sebisanya (Best-effort)
        replicated_to = []
        for node in OTHER_NODES:
            if not node: continue
            try:
                requests.post(f"http://{node}:5000/replicate", json={"value": new_val}, timeout=1)
                replicated_to.append(node)
            except:
                pass
        return jsonify({
            "status": "Success", 
            "message": f"Data diterima oleh {NODE_NAME}. Berhasil direplikasi ke: {replicated_to}."
        })

@app.route('/replicate', methods=['POST'])
def replicate():
    db["data"] = request.json.get("value")
    return jsonify({"status": "Replicated"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
from flask import Flask, request, jsonify, render_template_string
import requests
import time
import os

app = Flask(__name__)

PRINTER_IP = os.environ.get("PRINTER_IP")
PRINTER_PORT = os.environ.get("PRINTER_PORT", "7125")
BASE_URL = f"http://{PRINTER_IP}:{PRINTER_PORT}"

dryer_states = {
    0: {"end_time": 0, "target_temp": 0},
    1: {"end_time": 0, "target_temp": 0}
}

with open("index.html", "r", encoding="utf-8") as f:
    html_template = f.read()

@app.route('/')
def index():
    return render_template_string(html_template)

@app.route('/status', methods=['GET'])
def get_status():
    current_time = time.time()
    response_data = {}
    
    for dryer_id, state in dryer_states.items():
        end_time = state["end_time"]
        target_temp = state["target_temp"]
        
        if end_time > current_time:
            response_data[dryer_id] = {
                "seconds": int(end_time - current_time),
                "temp": target_temp
            }
        else:
            response_data[dryer_id] = {
                "seconds": 0,
                "temp": 0
            }
            
    return jsonify(response_data), 200

@app.route('/sync', methods=['POST'])
def sync_with_printer():
    url = f"{BASE_URL}/printer/objects/query?filament_hub"
    
    try:
        response = requests.post(url, json={}, timeout=5)
        data = response.json()
        
        filament_hubs = data.get("result", {}).get("status", {}).get("filament_hub", {}).get("filament_hubs", [])
        
        for hub in filament_hubs:
            hub_id = int(hub.get("id", 0))
            dryer_status = hub.get("dryer_status", {})
            
            if dryer_status.get("status") == "drying":
                remain_seconds = int(dryer_status.get("remain_time", 0))
                target_temp = int(dryer_status.get("target_temp", 0))
                
                if remain_seconds > 0:
                    dryer_states[hub_id] = {
                        "end_time": time.time() + remain_seconds,
                        "target_temp": target_temp
                    }
                else:
                    dryer_states[hub_id] = {"end_time": 0, "target_temp": 0}
            else:
                dryer_states[hub_id] = {"end_time": 0, "target_temp": 0}
                
        return jsonify({"status": "success", "message": "Synchronized with Klipper successfully."}), 200
        
    except Exception as e:
        return jsonify({"status": "error", "message": f"Failed to connect to printer: {str(e)}"}), 500

@app.route('/action', methods=['POST'])
def action():
    data = request.json
    action_type = data.get('action')
    dryer_id = int(data.get('id', 0))
    
    endpoint_url = f"{BASE_URL}/printer/filament_hub"
    
    try:
        if action_type == 'start':
            duration_minutes = int(data.get('duration', 120))
            target_temperature = int(data.get('temp', 60))
            
            payload = {
                "id": dryer_id,
                "temp": target_temperature,
                "fan_speed": 50.0,
                "duration": duration_minutes
            }
            url = f"{endpoint_url}/start_drying"
            
            response = requests.post(url, json=payload, timeout=5)
            
            dryer_states[dryer_id] = {
                "end_time": time.time() + (duration_minutes * 60),
                "target_temp": target_temperature
            }
            
        else:
            payload = {"id": dryer_id}
            url = f"{endpoint_url}/stop_drying"
            
            response = requests.post(url, json=payload, timeout=5)
            dryer_states[dryer_id] = {"end_time": 0, "target_temp": 0}
            
        return jsonify({"status": "success", "printer_response": response.json()}), 200
        
    except requests.exceptions.RequestException as e:
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=9393)

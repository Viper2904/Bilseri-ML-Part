import requests
import json
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import firebase_admin
from firebase_admin import credentials, firestore

SERVER_URL = "http://127.0.0.1:8000/analyze/"
USER_ID = "app-ui-user-001"

try:
    cred = credentials.Certificate("firebase-service-account.json")
    firebase_admin.initialize_app(cred)
    db = firestore.client()
    print("✅ Firebase connection established in the app.")
except Exception as e:
    print(f"❌ CRITICAL ERROR: Could not connect to Firebase: {e}")
    db = None

def generate_sample_trajectory(num_points=31):
    """Creates a list of realistic-looking GPS points for testing."""
    points = []
    start_lat, start_lon = 25.578, 91.88
    current_time = datetime.utcnow()
    for i in range(num_points):
        point = {
            "latitude": start_lat + (0.0001 * i),
            "longitude": start_lon + (0.0001 * i),
            "timestamp": (current_time + timedelta(seconds=i*5)).isoformat() + "Z"
        }
    points.append(point)
    return points

class SafetyAnalysisApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Tourist Safety Analyzer")
        self.root.geometry("450x350")

        style = ttk.Style()
        style.configure("TButton", font=("Helvetica", 12), padding=10)
        style.configure("TLabel", font=("Helvetica", 11), padding=5)
        style.configure("Result.TLabel", font=("Helvetica", 12, "bold"))
        style.configure("Header.TLabel", font=("Helvetica", 14, "bold"))

        main_frame = ttk.Frame(root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        ttk.Label(main_frame, text="Real-Time Analysis Results", style="Header.TLabel").pack(pady=(0, 15))

        self.result_vars = {
            "Is Anomaly": tk.StringVar(value="..."),
            "Reconstruction Error": tk.StringVar(value="..."),
            "Predicted Safety Score": tk.StringVar(value="..."),
            "Status": tk.StringVar(value="Ready.")
        }
        
        for key, var in self.result_vars.items():
            frame = ttk.Frame(main_frame)
            ttk.Label(frame, text=f"{key}:", style="TLabel", width=22).pack(side=tk.LEFT)
            ttk.Label(frame, textvariable=var, style="Result.TLabel").pack(side=tk.LEFT)
            frame.pack(fill=tk.X, pady=2)

        self.analyze_button = ttk.Button(main_frame, text="Analyze Trajectory", command=self.trigger_analysis, style="TButton")
        self.analyze_button.pack(pady=20, fill=tk.X)

        if db:
            self.setup_firebase_listener()
        else:
            self.result_vars["Status"].set("❌ Firebase not connected.")

    def on_new_analysis(self, doc_snapshot, changes, read_time):
        """Callback function for the Firebase listener."""
        for change in changes:
            if change.type.name == 'ADDED':
                result_data = change.document.to_dict()
                print("Received new data from Firebase:", result_data)
                
                self.result_vars["Is Anomaly"].set(str(result_data.get("is_anomaly", "N/A")))
                self.result_vars["Reconstruction Error"].set(f"{result_data.get('reconstruction_error', 0):.4f}")
                self.result_vars["Predicted Safety Score"].set(f"{result_data.get('predicted_safety_score', 0):.2f}")
                self.result_vars["Status"].set("✅ Latest result received!")
                
    def setup_firebase_listener(self):
        """Creates a listener that watches for new results for our specific user."""
        query = db.collection("analysis_results").where("user_id", "==", USER_ID).order_by("timestamp", direction=firestore.Query.DESCENDING).limit(1)
        
        query.on_snapshot(self.on_new_analysis)
        self.result_vars["Status"].set("👂 Listening for results...")

    def trigger_analysis(self):
        """Sends a request to the server to START the analysis."""
        self.result_vars["Status"].set("🚀 Triggering analysis...")
        self.root.update_idletasks()

        payload = {
            "user_id": USER_ID,
            "points": generate_sample_trajectory(31)
        }

        def request_task():
            try:
                requests.post(SERVER_URL, json=payload, timeout=10)
                self.result_vars["Status"].set("⏳ Analysis in progress...")
            except requests.exceptions.RequestException as e:
                self.result_vars["Status"].set("❌ Failed to trigger analysis.")
                messagebox.showerror("API Error", f"Could not trigger analysis on the server:\n{e}")

        threading.Thread(target=request_task, daemon=True).start()

if __name__ == "__main__":
    app_root = tk.Tk()
    app = SafetyAnalysisApp(app_root)
    app_root.mainloop()



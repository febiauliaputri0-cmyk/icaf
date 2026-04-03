import tkinter as tk
from tkinter import ttk
from tkinter import messagebox
import pyttsx3
import threading

# ==========================================
# LAYER 2: BACKEND LOGIC (ICAF EdgeTransit)
# ==========================================
class EdgeTransitSystem:
    def __init__(self, platform_name, a_total, a_clearance, a_deadzone, rho_max, staf_bertugas=5):
        self.platform_name = platform_name
        self.c_eff = (a_total - a_clearance - a_deadzone) * rho_max
        self.current_load = 0
        self.staf_bertugas = staf_bertugas

    def update_load(self, afc_pred_in, tof_transfer_in, tof_exit_out, train_depart_out):
        total_inflow = afc_pred_in + tof_transfer_in
        total_outflow = tof_exit_out + train_depart_out
        beban_kotor = self.current_load + total_inflow - total_outflow
        self.current_load = max(0, beban_kotor - self.staf_bertugas)
        return self.current_load

    def evaluate_state(self):
        r_t = (self.current_load / self.c_eff) * 100
        
        if r_t < 70:
            return "HIJAU (Aman)", "Akses Normal. Relai Terkunci.", "Layar: ETA 3 Menit. Zona C kosong.", "#2ecc71"
        elif 70 <= r_t < 95:
            return "KUNING (Waspada)", "METERING AKTIF: Delay Gate (Buka-Tutup Bertahap).", "Layar: Peron Padat. Antrean diatur.", "#f1c40f"
        else: 
            return "MERAH (Bahaya)", "AKSES DIBLOKIR: Gate Dikunci. Fail-safe Siaga.", "Layar: PERON PENUH. TUNGGU DI LOBI.", "#e74c3c"


# ==========================================
# LAYER 3: DASHBOARD GUI & AUDIO (Public Address)
# ==========================================
class OCCDashboard:
    def __init__(self, root, system):
        self.root = root
        self.system = system
        self.previous_status = "HIJAU (Aman)" # Pelacak perubahan status
        
        self.root.title("ICAF EdgeTransit - OCC Dashboard PoC")
        self.root.geometry("600x650")
        self.root.configure(bg="#2c3e50")

        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TLabel", background="#2c3e50", foreground="#ecf0f1", font=("Arial", 11))
        style.configure("TButton", font=("Arial", 11, "bold"), background="#3498db", foreground="white")
        style.configure("Header.TLabel", font=("Arial", 16, "bold"), foreground="#f39c12")

        self.create_widgets()
        self.update_display() 

    # --- Fungsi Pemicu Suara (Berjalan di Background) ---
    def play_voice(self, text):
        def run_speech():
            engine = pyttsx3.init()
            
            # --- MENCARI SUARA BAHASA INDONESIA ---
            voices = engine.getProperty('voices')
            for voice in voices:
                # Mencari ID suara bawaan Windows (biasanya bernama 'Andika' atau 'Gadis' atau ada tag 'id-ID')
                if 'Indonesian' in voice.name or 'id-ID' in voice.id or 'Andika' in voice.name or 'Gadis' in voice.name:
                    engine.setProperty('voice', voice.id)
                    break
            
            engine.setProperty('rate', 140) # Kecepatan bicara (bisa dinaikkan/diturunkan)
            engine.say(text)
            engine.runAndWait()
        
        # Menggunakan Thread agar GUI tidak macet saat mesin sedang bersuara
        threading.Thread(target=run_speech, daemon=True).start()

    def create_widgets(self):
        ttk.Label(self.root, text="ICAF EdgeTransit Innovators", style="Header.TLabel").pack(pady=(20, 5))
        ttk.Label(self.root, text=f"Simulasi: {self.system.platform_name} | Kapasitas: {int(self.system.c_eff)} Orang").pack(pady=(0, 20))

        input_frame = tk.Frame(self.root, bg="#34495e", padx=20, pady=20)
        input_frame.pack(fill="x", padx=30, pady=10)

        ttk.Label(input_frame, text="Simulasi Input Sensor (Orang/Menit):", font=("Arial", 11, "bold")).grid(row=0, column=0, columnspan=2, pady=(0, 10), sticky="w")

        self.var_afc = tk.IntVar(value=0)
        self.var_transfer = tk.IntVar(value=0)
        self.var_exit = tk.IntVar(value=0)
        self.var_train = tk.IntVar(value=0)

        ttk.Label(input_frame, text="Prediksi AFC Masuk:").grid(row=1, column=0, sticky="w", pady=5)
        ttk.Entry(input_frame, textvariable=self.var_afc, width=15).grid(row=1, column=1, pady=5)

        ttk.Label(input_frame, text="Sensor ToF Transfer Masuk:").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Entry(input_frame, textvariable=self.var_transfer, width=15).grid(row=2, column=1, pady=5)

        ttk.Label(input_frame, text="Sensor ToF Keluar Peron:").grid(row=3, column=0, sticky="w", pady=5)
        ttk.Entry(input_frame, textvariable=self.var_exit, width=15).grid(row=3, column=1, pady=5)

        ttk.Label(input_frame, text="Penumpang Naik Kereta (Berangkat):").grid(row=4, column=0, sticky="w", pady=5)
        ttk.Entry(input_frame, textvariable=self.var_train, width=15).grid(row=4, column=1, pady=5)

        sim_btn = ttk.Button(self.root, text="Kirim Data Sensor & Proses", command=self.process_data)
        sim_btn.pack(pady=15)

        self.dash_frame = tk.Frame(self.root, bg="#ecf0f1", bd=5, relief="groove", padx=10, pady=10)
        self.dash_frame.pack(fill="both", expand=True, padx=30, pady=(0, 20))

        self.lbl_status = tk.Label(self.dash_frame, text="STATUS", font=("Arial", 20, "bold"), fg="white", bg="grey", pady=10)
        self.lbl_status.pack(fill="x", pady=(0, 15))

        self.lbl_load = tk.Label(self.dash_frame, text="Beban Aktual: 0 Orang", font=("Arial", 14), bg="#ecf0f1", fg="#2c3e50")
        self.lbl_load.pack(anchor="w", pady=2)

        self.lbl_ratio = tk.Label(self.dash_frame, text="Rasio R(t): 0.0%", font=("Arial", 14), bg="#ecf0f1", fg="#2c3e50")
        self.lbl_ratio.pack(anchor="w", pady=2)

        self.lbl_gate = tk.Label(self.dash_frame, text="Gate: -", font=("Arial", 12, "italic"), bg="#ecf0f1", fg="#c0392b")
        self.lbl_gate.pack(anchor="w", pady=(10, 2))

        self.lbl_pids = tk.Label(self.dash_frame, text="Layar: -", font=("Arial", 12, "italic"), bg="#ecf0f1", fg="#2980b9")
        self.lbl_pids.pack(anchor="w", pady=2)

    def process_data(self):
        try:
            afc = self.var_afc.get()
            transfer = self.var_transfer.get()
            keluar = self.var_exit.get()
            kereta = self.var_train.get()

            self.system.update_load(afc, transfer, keluar, kereta)
            self.update_display()
            
            self.var_afc.set(0); self.var_transfer.set(0)
            self.var_exit.set(0); self.var_train.set(0)

        except tk.TclError:
            messagebox.showerror("Error Input", "Mohon masukkan angka yang valid.")

    def update_display(self):
        status_text, gate_action, pids_action, color_code = self.system.evaluate_state()
        r_t = (self.system.current_load / self.system.c_eff) * 100

        # --- LOGIKA PEMICU SUARA BERDASARKAN PERUBAHAN STATUS ---
        if status_text != self.previous_status:
            if "KUNING" in status_text:
                self.play_voice("Perhatian, peron mulai padat. Sistem buka tutup gerbang diaktifkan. Mohon antre dengan tertib.")
            elif "MERAH" in status_text:
                self.play_voice("Bahaya, peron penuh. Gerbang akses ditutup sementara. Mohon tunggu di area lobi.")
            elif "HIJAU" in status_text and self.previous_status != "HIJAU (Aman)":
                self.play_voice("Kondisi peron kembali normal. Gerbang akses dibuka.")
            
            # Perbarui pelacak status
            self.previous_status = status_text

        self.lbl_status.config(text=f"STATUS: {status_text}", bg=color_code)
        self.lbl_load.config(text=f"Beban Aktual (Load): {self.system.current_load} Orang")
        self.lbl_ratio.config(text=f"Rasio Kapasitas R(t): {r_t:.1f} %")
        self.lbl_gate.config(text=f"Aksi Aktuator Gate: {gate_action}")
        self.lbl_pids.config(text=f"Aksi Layar PIDS: {pids_action}")

# ==========================================
# INISIALISASI APLIKASI
# ==========================================
if __name__ == "__main__":
    peron_manggarai = EdgeTransitSystem(
        platform_name="Peron 12 Manggarai",
        a_total=600, 
        a_clearance=60, 
        a_deadzone=40, 
        rho_max=4,
        staf_bertugas=5
    )

    root = tk.Tk()
    app = OCCDashboard(root, peron_manggarai)
    root.mainloop()
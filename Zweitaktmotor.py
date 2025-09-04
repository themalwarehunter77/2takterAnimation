import tkinter as tk
from tkinter import filedialog, messagebox
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.patches import Polygon, Circle, Rectangle
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.animation import FuncAnimation

# --- Konstanten für die Motorgeometrie ---
CRANK_RADIUS = 0.6
CONROD_LENGTH = 2.0
PISTON_HEIGHT = 0.5
PISTON_HUMP_HEIGHT = 0.4
PISTON_Y_TDC = CONROD_LENGTH + CRANK_RADIUS

# Zentrum der Kurbelwelle
CRANK_CENTER = np.array([0, -0.7])

class LiveAnimationApp:
    def __init__(self, master):
        self.master = master
        self.master.title("2D Zweitaktmotor-Simulator (Finale Skizze)")
        self.master.geometry("900x750")

        self.animation_running = False
        self.animation = None
        
        self.animation_frame = tk.Frame(self.master)
        self.animation_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.control_frame = tk.Frame(self.master, width=250, padx=10, pady=10)
        self.control_frame.pack(side=tk.RIGHT, fill=tk.Y); self.control_frame.pack_propagate(False)
        
        self.setup_controls()
        self.setup_animation_canvas()

    def setup_animation_canvas(self):
        self.fig = Figure(figsize=(7, 7), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.ax.set_facecolor('white')
        self.ax.set_xlim(-3, 3); self.ax.set_ylim(-4, 4.5)
        self.ax.set_aspect('equal', adjustable='box'); self.ax.set_xticks([]); self.ax.set_yticks([])

        self.ax.grid(True, which='both', linestyle='-', linewidth=0.5, color='gray')
        self.ax.minorticks_on()
        self.ax.grid(which='minor', linestyle=':', linewidth=0.5, color='lightgray')
        
        # =====================================================================
        # --- 1. GEOMETRIE DEFINITION ---
        # =====================================================================
        
        # --- HIER IST DIE ÄNDERUNG: Gehäuse wird aus 2 Teilen konstruiert ---
        
        # Teil A: Der komplette Innenraum als weiße Form (inkl. Überströmkanal)
        inner_volume_verts = [
            (-1.2, 3.6), (1.2, 3.6),       # Zylinderdecke
            (1.2, 1.8),                    # Rechte Wand bis Überströmer-Austritt
            (1.6, 1.8), (1.6, -2.5),       # Innere Wand des Überströmkanals
            (-1.6, -2.5),                  # Boden Kurbelgehäuse
            (-1.6, -1.0), (-1.2, -1.0),    # Linke Wand Kurbelgehäuse
            (-1.2, 3.6)                    # Linke Zylinderwand
        ]

        # Teil B: Der äußere Umriss des Gehäuses (asymmetrisch)
        outer_casing_verts = [
            (-1.4, 3.8), (1.4, 3.8),       # Zylinderkopf außen
            (2.0, -1.0), (2.0, -2.8),      # Rechte Wand Kurbelgehäuse (breit)
            (-1.8, -2.8), (-1.8, -1.0),    # Linke Wand Kurbelgehäuse (schmal)
            (-1.4, -1.0),                  # Linke Zylinderwand außen
            (-1.4, 2.2), (-2.0, 2.2), (-2.0, 1.8), (-1.4, 1.8), # Auslass
            (-1.4, 1.2), (-2.0, 1.2), (-2.0, 0.8), (-1.4, 0.8), # Einlass
            (-1.4, 3.8)
        ]
        
        # Andere statische Formen
        crank_path_params = {'center': CRANK_CENTER, 'radius': CRANK_RADIUS * 1.6}
        sparkplug_body_params = {'xy': (-0.4, 3.8), 'width': 0.8, 'height': 0.4}
        sparkplug_top_line = {'x': [-0.2, 0.2], 'y': [4.2, 4.2]}; sparkplug_top_pin = {'x': [0, 0], 'y': [4.2, 4.4]}
        crank_web_params = {'center': CRANK_CENTER, 'radius': CRANK_RADIUS * 1.1}
        crank_pin_params = {'center': CRANK_CENTER, 'radius': 0.2}

        # =====================================================================
        # --- 2. ZEICHNEN DER ELEMENTE ---
        # =====================================================================

        self.ax.add_patch(Polygon(inner_volume_verts, facecolor='white', ec='black', lw=1.5, zorder=1))
        self.ax.add_patch(Polygon(outer_casing_verts, fill=False, ec='#FF4500', lw=3, zorder=2))

        self.ax.add_patch(Circle(crank_path_params['center'], crank_path_params['radius'], fill=False, ec='#FF00FF', lw=3))
        self.ax.add_patch(Rectangle(**sparkplug_body_params, fill=False, ec='black', lw=2))
        self.ax.plot(sparkplug_top_line['x'], sparkplug_top_line['y'], 'black', lw=2)
        self.ax.plot(sparkplug_top_pin['x'], sparkplug_top_pin['y'], 'black', lw=2)
        
        self.piston = self.ax.add_patch(Polygon([[0,0]], fill=False, ec='#008000', lw=3, zorder=10))
        self.piston_rings = [self.ax.plot([], [], '#008000', lw=1.5)[0] for _ in range(3)]
        self.conrod = self.ax.plot([], [], '#008000', lw=3, solid_capstyle='round', zorder=9)[0]
        self.crank_web = self.ax.add_patch(Circle(crank_web_params['center'], crank_web_params['radius'], fill=False, ec='#008000', lw=3, zorder=8))
        self.crank_pin = self.ax.add_patch(Circle(crank_pin_params['center'], crank_pin_params['radius'], fill=False, ec='#FF00FF', lw=2, zorder=9))
        self.spark, = self.ax.plot([], [], '*', c='yellow', mec='red', ms=25, visible=False, zorder=20)
        
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.animation_frame); self.canvas.draw(); self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

    def update_animation(self, frame):
        angle = -frame * np.pi / 30.0
        crank_pin_pos_vector = CRANK_CENTER + np.array([CRANK_RADIUS * np.cos(angle), CRANK_RADIUS * np.sin(angle)])
        
        delta_x = crank_pin_pos_vector[0]
        sqrt_val = max(0, CONROD_LENGTH**2 - delta_x**2) 
        piston_y = crank_pin_pos_vector[1] + np.sqrt(sqrt_val)
        piston_pin_pos_vector = np.array([0, piston_y])

        p_top = piston_pin_pos_vector[1] + PISTON_HEIGHT
        p_bot = piston_pin_pos_vector[1]
        piston_verts = [(-1.0,p_bot),(1.0,p_bot),(1.0,p_top),(0.6,p_top),(0.0,p_top+PISTON_HUMP_HEIGHT),(-1.0,p_top)] # Kolbenbreite angepasst
        self.piston.set_xy(piston_verts)
        for i, line in enumerate(self.piston_rings):
            y_ring = p_top - 0.1 - i*0.1; line.set_data([-1.0, 1.0], [y_ring, y_ring])
        
        self.conrod.set_data([crank_pin_pos_vector[0], piston_pin_pos_vector[0]], [crank_pin_pos_vector[1], piston_pin_pos_vector[1]])
        self.crank_web.set_center(CRANK_CENTER)
        self.crank_pin.set_center(crank_pin_pos_vector)
        
        angle_deg = (np.degrees(angle) % 360 + 360) % 360
        if 265 < angle_deg < 280:
            self.spark.set_data([0], [3.5]); self.spark.set_visible(True)
        else: self.spark.set_visible(False)
        
        return (self.piston, self.conrod, self.crank_web, self.crank_pin, self.spark) + tuple(self.piston_rings)

    # --- Unveränderte Hilfs- und Steuerungsfunktionen ---
    def setup_controls(self):
        live_label=tk.Label(self.control_frame,text="Live-Steuerung",font=("Helvetica",16,"bold"));live_label.pack(pady=10);self.toggle_button=tk.Button(self.control_frame,text="Start Animation",command=self.toggle_animation);self.toggle_button.pack(pady=5,fill=tk.X);speed_label=tk.Label(self.control_frame,text="Live-Geschwindigkeit (FPS):");speed_label.pack(pady=5);self.speed_slider=tk.Scale(self.control_frame,from_=5,to=120,orient="horizontal",command=self.change_speed);self.speed_slider.set(30);self.speed_slider.pack(pady=5,fill=tk.X);save_label=tk.Label(self.control_frame,text="Animation Speichern",font=("Helvetica",16,"bold"));save_label.pack(pady=(20,10));duration_label=tk.Label(self.control_frame,text="Dauer der Aufnahme (Sekunden):");duration_label.pack(pady=5);self.duration_slider=tk.Scale(self.control_frame,from_=1,to=10,orient="horizontal");self.duration_slider.set(5);self.duration_slider.pack(pady=5,fill=tk.X);self.save_button=tk.Button(self.control_frame,text="Speichern unter...",command=self.save_animation);self.save_button.pack(pady=10,fill=tk.X);self.status_label=tk.Label(self.control_frame,text="Status: Bereit",relief="sunken",wraplength=230);self.status_label.pack(side=tk.BOTTOM,pady=10,fill=tk.X);quit_button=tk.Button(self.control_frame,text="Programm beenden",command=self.quit_app);quit_button.pack(side=tk.BOTTOM,pady=5,fill=tk.X)
    def toggle_animation(self):
        if self.animation_running: self.animation.event_source.stop(); self.toggle_button.config(text="Start Animation"); self.animation_running = False
        else:
            if self.animation is None: self.animation = FuncAnimation(self.fig, self.update_animation, frames=None, interval=1000/self.speed_slider.get(), blit=True, cache_frame_data=False)
            else: self.animation.event_source.start()
            self.toggle_button.config(text="Stop Animation"); self.animation_running = True
        self.canvas.draw()
    def change_speed(self, value):
        if self.animation and self.animation.event_source is not None: self.animation.event_source.interval = 1000 / float(value)
    def save_animation(self):
        filepath = filedialog.asksaveasfilename(title="Animation speichern", defaultextension=".gif", filetypes=[("GIF Animation", "*.gif"), ("MP4 Video", "*.mp4")])
        if not filepath: return
        fps, duration = self.speed_slider.get(), self.duration_slider.get(); total_frames = int(fps * duration)
        self.toggle_button.config(state="disabled"); self.save_button.config(state="disabled")
        try:
            anim = FuncAnimation(self.fig, self.update_animation, frames=total_frames, blit=True)
            def progress(c, t): self.status_label.config(text=f"Speichere... {int((c/t)*100)}%"); self.master.update_idletasks()
            anim.save(filepath, writer='pillow', fps=fps, progress_callback=progress)
            messagebox.showinfo("Erfolg", f"Gespeichert unter:\n{filepath}")
        except Exception as e: messagebox.showerror("Fehler", f"Fehler:\n{e}")
        finally:
            self.toggle_button.config(state="normal"); self.save_button.config(state="normal"); self.status_label.config(text="Status: Bereit"); self.canvas.draw()
    def quit_app(self): self.master.quit(); self.master.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = LiveAnimationApp(root)
    root.mainloop()
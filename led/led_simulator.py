
import tkinter as tk


class LEDSimulator:
    """Simulateur graphique du panneau LED GreenUCA."""

    # Messages associés aux statuts du contrat commun
    MESSAGES = {
        "helmet": "MERCI ! ROULEZ PRUDEMMENT",
        "no_helmet": "DANGER ! PORTEZ VOTRE CASQUE",
        "uncertain": "RESPECTEZ LE CODE DE LA ROUTE"
    }

    DEFAULT_MESSAGE = "GREEN UCA"

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("PFS GreenUCA - Simulateur LED")
        self.root.geometry("800x400")
        self.root.configure(bg="#202020")
        self.root.resizable(False, False)

        self.timer_id = None

        # Titre
        title = tk.Label(
            self.root,
            text="SIMULATEUR DU PANNEAU LED",
            font=("Arial", 16, "bold"),
            fg="white",
            bg="#202020"
        )
        title.pack(pady=15)

        # Zone d'affichage du panneau
        self.display = tk.Label(
            self.root,
            text=self.DEFAULT_MESSAGE,
            font=("Arial", 28, "bold"),
            fg="#FFD700",
            bg="black",
            width=32,
            height=4,
            wraplength=650,
            justify="center"
        )
        self.display.pack(pady=15, padx=20)

        # Boutons de simulation
        controls = tk.Frame(self.root, bg="#202020")
        controls.pack(pady=15)

        tk.Button(
            controls,
            text="Sans casque",
            command=lambda: self.show_status("no_helmet"),
            width=16
        ).grid(row=0, column=0, padx=5)

        tk.Button(
            controls,
            text="Avec casque",
            command=lambda: self.show_status("helmet"),
            width=16
        ).grid(row=0, column=1, padx=5)

        tk.Button(
            controls,
            text="Incertain",
            command=lambda: self.show_status("uncertain"),
            width=16
        ).grid(row=0, column=2, padx=5)

        tk.Button(
            controls,
            text="Effacer",
            command=self.clear,
            width=12
        ).grid(row=0, column=3, padx=5)

    def show(self, message: str, duree: float):
        """
        Affiche un message pendant au moins la durée demandée.
        Conforme à l'interface Afficheur du contrat commun.
        """

        # Annuler le précédent retour automatique
        if self.timer_id is not None:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None

        self.display.config(text=message)

        # Programmer le retour au message par défaut
        if duree > 0:
            self.timer_id = self.root.after(
                int(duree * 1000),
                self.clear
            )

    def show_status(self, status: str, duree: float = 5):
        """Affiche automatiquement le message correspondant au statut."""

        message = self.MESSAGES.get(
            status,
            "PRUDENCE ! RESPECTEZ LE CODE DE LA ROUTE"
        )

        self.show(message, duree)

    def clear(self):
        """Efface le message et rétablit l'affichage par défaut."""

        if self.timer_id is not None:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None

        self.display.config(text=self.DEFAULT_MESSAGE)

    def run(self):
        """Lance la fenêtre du simulateur."""
        self.root.mainloop()


if __name__ == "__main__":
    simulator = LEDSimulator()
    simulator.run()


class LEDDriver:
    """Interface de pilotage du panneau LED physique GreenUCA.

    Le protocole de communication sera ajouté après identification
    du contrôleur du panneau.
    """

    def __init__(self):
        self.connected = False

    def connect(self):
        """Établit la connexion avec le contrôleur LED."""
        raise NotImplementedError(
            "Le protocole du contrôleur LED reste à identifier."
        )

    def show(self, message: str, duree: float):
        """Affiche un message pendant la durée demandée."""
        raise NotImplementedError(
            "Le protocole d'affichage reste à implémenter."
        )

    def clear(self):
        """Efface le message affiché sur le panneau."""
        raise NotImplementedError(
            "Le protocole d'effacement reste à implémenter."
        )

    def disconnect(self):
        """Ferme la connexion avec le contrôleur LED."""
        self.connected = False

# Rappels

Une petite appli de rappels : l'utilisateur crée un rappel avec une date, l'ordonnanceur l'envoie par notification.
Le contrôle de l'ordonnanceur tourne toutes les 15 minutes ; l'envoi est mis en file puis traité par un seul worker.

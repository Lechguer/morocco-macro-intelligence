// Locale francaise pour Plotly : noms de mois, separateurs, libelles de la barre d'outils.
(function enregistrer() {
  if (!(window.Plotly && window.Plotly.register)) { return setTimeout(enregistrer, 30); }
  window.Plotly.register({
    moduleType: "locale", name: "fr",
    dictionary: { "Download plot as a png": "Télécharger en PNG", "Download plot": "Télécharger",
                  "Double-click to zoom back out": "Double-cliquez pour revenir au zoom initial" },
    format: {
      days: ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"],
      shortDays: ["dim.", "lun.", "mar.", "mer.", "jeu.", "ven.", "sam."],
      months: ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
               "septembre", "octobre", "novembre", "décembre"],
      shortMonths: ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août",
                    "sept.", "oct.", "nov.", "déc."],
      date: "%d/%m/%Y", decimal: ",", thousands: " "
    }
  });
})();

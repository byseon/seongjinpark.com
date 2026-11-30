(() => { let theme; try { theme = localStorage.getItem('seon-theme'); } catch {} document.documentElement.dataset.theme = theme === 'dark' ? 'dark' : 'light'; })();

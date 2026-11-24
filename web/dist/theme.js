// Aplicar antes do CSS evita mostrar o tema errado durante o carregamento.
(() => {
  const storageKey = 'bsbora.theme';
  const root = document.documentElement;
  const browserColors = { dark: '#0c1623', light: '#f5f9fc' };
  let theme = 'dark';

  try {
    const saved = localStorage.getItem(storageKey);
    if (saved === 'dark' || saved === 'light') theme = saved;
  } catch {
    // A troca continua disponível mesmo sem armazenamento no navegador.
  }

  function applyTheme(next, save = false) {
    theme = next;
    root.dataset.theme = next;
    document.querySelector('meta[name="theme-color"]').content = browserColors[next];

    const button = document.getElementById('theme-toggle');
    if (button) {
      const label = next === 'dark' ? 'Ativar tema claro' : 'Ativar tema escuro';
      button.setAttribute('aria-label', label);
      button.title = label;
    }

    if (save) {
      try {
        localStorage.setItem(storageKey, next);
      } catch {
        // O tema escolhido permanece ativo nesta página.
      }
    }
  }

  applyTheme(theme);
  document.addEventListener('DOMContentLoaded', () => {
    applyTheme(theme);
    document.getElementById('theme-toggle')?.addEventListener('click', () => {
      applyTheme(theme === 'dark' ? 'light' : 'dark', true);
    });
  });
})();

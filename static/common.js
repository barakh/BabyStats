// Shared client-side helpers used across all templates.
function getCookie(name) {
  const m = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
  return m ? decodeURIComponent(m.pop()) : '';
}

function getTheme() {
  const t = getCookie('theme');
  return (t === 'dark' || t === 'light') ? t : 'light';
}

function refreshThemeButton() {
  const btn = document.getElementById('themeToggleBtn');
  if (btn) {
    const dark = document.documentElement.classList.contains('dark');
    btn.innerHTML = dark ? '☀️' : '🌙';
    btn.title = dark ? 'מעבר למצב בהיר' : 'מעבר למצב כהה';
  }
}

function applyTheme() {
  const theme = getTheme();
  document.documentElement.classList.toggle('dark', theme === 'dark');
  refreshThemeButton();
  return theme;
}

function setTheme(theme) {
  document.cookie = 'theme=' + encodeURIComponent(theme) + ';max-age=31536000;path=/';
  document.documentElement.classList.toggle('dark', theme === 'dark');
  refreshThemeButton();
}

function toggleTheme() {
  setTheme(document.documentElement.classList.contains('dark') ? 'light' : 'dark');
}
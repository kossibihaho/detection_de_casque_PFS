/* Page de connexion : bouton « œil » pour afficher ou masquer le mot de passe.
 * Sans JavaScript le bouton reste caché et le formulaire fonctionne normalement. */
(function () {
  'use strict';
  const eye = document.getElementById('eye');
  const input = document.getElementById('password');
  if (!eye || !input) return;
  eye.hidden = false;
  eye.addEventListener('click', () => {
    const show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    eye.setAttribute('aria-pressed', String(show));
    eye.setAttribute('aria-label', show ? 'Masquer le mot de passe' : 'Afficher le mot de passe');
    eye.classList.toggle('on', show);
    input.focus();
  });
})();

// Comportements communs de l'interface
(function () {
  // Barre latérale sur mobile
  var sidebar = document.querySelector('.sidebar');
  document.querySelectorAll('[data-sidebar-toggle]').forEach(function (btn) {
    btn.addEventListener('click', function () { sidebar && sidebar.classList.toggle('open'); });
  });
  var backdrop = document.querySelector('.sidebar-backdrop');
  if (backdrop) backdrop.addEventListener('click', function () { sidebar.classList.remove('open'); });

  // Confirmation avant une action sensible : <form data-confirm="Texte ?">
  document.querySelectorAll('form[data-confirm]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      if (!window.confirm(form.getAttribute('data-confirm'))) e.preventDefault();
    });
  });

  // Case « tout sélectionner » pour les actions groupées
  document.querySelectorAll('[data-check-all]').forEach(function (master) {
    var name = master.getAttribute('data-check-all');
    var boxes = document.querySelectorAll('input[type=checkbox][name="' + name + '"]');
    var counter = document.querySelector('[data-selected-count]');
    var actions = document.querySelectorAll('[data-needs-selection]');
    function refresh() {
      var n = Array.prototype.filter.call(boxes, function (b) { return b.checked; }).length;
      if (counter) counter.textContent = n;
      actions.forEach(function (a) { a.disabled = n === 0; });
      master.checked = n > 0 && n === boxes.length;
      master.indeterminate = n > 0 && n < boxes.length;
    }
    master.addEventListener('change', function () {
      boxes.forEach(function (b) { b.checked = master.checked; });
      refresh();
    });
    boxes.forEach(function (b) { b.addEventListener('change', refresh); });
    refresh();
  });

  // Bouton d'action sur une seule ligne d'un tableau à sélection multiple
  document.querySelectorAll('[data-only-row]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      btn.form.querySelectorAll('input[type=checkbox][name=ids]').forEach(function (b) { b.checked = false; });
      var box = btn.closest('tr').querySelector('input[type=checkbox][name=ids]');
      if (box) box.checked = true;
    });
  });

  // Copier dans le presse-papiers : <button data-copy="texte">
  document.querySelectorAll('[data-copy]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var text = btn.getAttribute('data-copy');
      if (navigator.clipboard) {
        navigator.clipboard.writeText(text).then(function () {
          var old = btn.innerHTML;
          btn.innerHTML = '<i class="bi bi-check2"></i> Copié';
          setTimeout(function () { btn.innerHTML = old; }, 1600);
        });
      }
    });
  });

  // Fermeture automatique des messages de succès
  document.querySelectorAll('.alert-success[data-autoclose]').forEach(function (el) {
    setTimeout(function () {
      if (window.bootstrap) bootstrap.Alert.getOrCreateInstance(el).close();
    }, 6000);
  });
})();

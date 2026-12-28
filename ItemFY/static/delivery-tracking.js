(() => {
  const root = document.getElementById('delivery-tracking');
  if (!root || root.dataset.status !== 'PROCURANDO') return;
  const endpoint = root.dataset.statusUrl;
  let checking = false;
  let failures = 0;
  const poll = async () => {
    if (checking || document.visibilityState === 'hidden') return;
    checking = true;
    try {
      const response = await fetch(endpoint, {
        credentials: 'same-origin',
        cache: 'no-store',
        headers: { Accept: 'application/json' },
      });
      if (response.status === 401) return;
      if (!response.ok) throw new Error('status');
      const data = await response.json();
      failures = 0;
      if (data.has_driver || data.status !== 'PROCURANDO') {
        window.location.reload();
      }
    } catch (_) {
      failures += 1;
    } finally {
      checking = false;
    }
  };
  window.setInterval(poll, 5000);
  window.setTimeout(poll, 900);
})();

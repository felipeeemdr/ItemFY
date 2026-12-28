(() => {
  const shiftButton = document.querySelector('[data-courier-shift]');
  if (shiftButton) {
    shiftButton.addEventListener('click', (event) => {
      const form = shiftButton.closest('form');
      if (!form || shiftButton.disabled) return;
      const lat = form.querySelector('[data-current-lat]');
      const lon = form.querySelector('[data-current-lon]');
      if (!lat || !lon || lat.value || !navigator.geolocation) return;
      event.preventDefault();
      shiftButton.disabled = true;
      shiftButton.textContent = 'Obtendo localização…';
      navigator.geolocation.getCurrentPosition((position) => {
        lat.value = position.coords.latitude.toFixed(7);
        lon.value = position.coords.longitude.toFixed(7);
        form.requestSubmit();
      }, () => {
        lat.value = '';
        lon.value = '';
        form.requestSubmit();
      }, { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 });
    });
  }

  let audioContext = null;
  document.querySelector('[data-enable-alerts]')?.addEventListener('click', async (event) => {
    if ('Notification' in window && Notification.permission === 'default') await Notification.requestPermission();
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (AudioCtx && !audioContext) audioContext = new AudioCtx();
    if (audioContext?.state === 'suspended') await audioContext.resume();
    const button = event.currentTarget;
    if (button) button.innerHTML = '<i data-lucide="bell-ring"></i> Alertas ativados';
    if (window.lucide) window.lucide.createIcons();
  });

  const ring = () => {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!audioContext && AudioCtx) audioContext = new AudioCtx();
    if (!audioContext || audioContext.state !== 'running') return;
    [0, 0.22, 0.44].forEach((delay) => {
      const oscillator = audioContext.createOscillator();
      const gain = audioContext.createGain();
      oscillator.type = 'sine';
      oscillator.frequency.value = 880;
      gain.gain.setValueAtTime(0.0001, audioContext.currentTime + delay);
      gain.gain.exponentialRampToValueAtTime(0.12, audioContext.currentTime + delay + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, audioContext.currentTime + delay + 0.14);
      oscillator.connect(gain);
      gain.connect(audioContext.destination);
      oscillator.start(audioContext.currentTime + delay);
      oscillator.stop(audioContext.currentTime + delay + 0.15);
    });
  };

  const offers = document.getElementById('courier-offers');
  const refreshStatus = document.getElementById('offer-refresh-status');
  const money = (value) => Number(value || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
  const buildOffer = (row) => {
    const card = document.createElement('article');
    card.className = 'courier-job-card courier-new-offer';
    card.dataset.offerId = String(row.ID_DEVOLUCAO);
    const head = document.createElement('div');
    head.className = 'courier-job-head';
    const title = document.createElement('strong');
    title.textContent = row.ITEM_NOME || 'Item para devolução';
    const badge = document.createElement('span');
    badge.className = 'delivery-status status-procurando';
    badge.textContent = 'Nova oferta';
    head.append(title, badge);
    const summary = document.createElement('div');
    summary.className = 'courier-offer-summary';
    const distance = document.createElement('span');
    distance.textContent = `${Number(row.DISTANCIA_KM || 0).toFixed(1).replace('.', ',')} km aproximados`;
    const payout = document.createElement('strong');
    payout.textContent = money(row.VALOR_ENTREGADOR);
    summary.append(distance, payout);
    const note = document.createElement('small');
    note.className = 'courier-privacy-note';
    note.textContent = 'Endereços completos liberados após aceitar.';
    const form = document.createElement('form');
    form.method = 'post';
    form.action = `/entregador/entrega/${encodeURIComponent(row.ID_DEVOLUCAO)}/aceitar`;
    const csrf = document.createElement('input');
    csrf.type = 'hidden';
    csrf.name = 'csrf_token';
    csrf.value = document.querySelector('meta[name="csrf-token"]')?.content || '';
    const button = document.createElement('button');
    button.type = 'submit';
    button.className = 'button button-primary button-full';
    button.textContent = 'Aceitar pedido';
    form.append(csrf, button);
    card.append(head, summary, note, form);
    return card;
  };

  if (offers && document.body.dataset.courierActive === 'true') {
    let previous = new Set(Array.from(offers.querySelectorAll('[data-offer-id]')).map((el) => el.dataset.offerId));
    const poll = async () => {
      try {
        const response = await fetch('/entregador/api/pedidos', {
          headers: { Accept: 'application/json' },
          credentials: 'same-origin',
          cache: 'no-store',
        });
        if (!response.ok) return;
        const data = await response.json();
        const rows = data.offers || [];
        if (refreshStatus) refreshStatus.textContent = `${rows.length} oferta(s) · atualizado agora`;
        const currentIds = new Set(rows.map((row) => String(row.ID_DEVOLUCAO)));
        const newItems = rows.filter((row) => !previous.has(String(row.ID_DEVOLUCAO)));
        offers.querySelectorAll('[data-offer-id]').forEach((card) => {
          if (!currentIds.has(card.dataset.offerId)) card.remove();
        });
        if (newItems.length) {
          document.getElementById('no-courier-offers')?.remove();
          ring();
          newItems.forEach((row) => offers.prepend(buildOffer(row)));
          if ('Notification' in window && Notification.permission === 'granted') {
            new Notification('Nova entrega disponível', { body: `${newItems.length} novo(s) pedido(s) no ItemFY.` });
          }
        }
        previous = currentIds;
      } catch (_) {
        if (refreshStatus) refreshStatus.textContent = 'Reconectando…';
      }
    };
    window.setInterval(poll, 15000);
  }
})();

(() => {
  const form = document.getElementById('return-flow-form');
  if (!form) return;
  const quoteButton = document.getElementById('calculate-delivery-quote');
  const preview = document.getElementById('delivery-quote-preview');
  const confirmedInput = document.getElementById('confirmar-estimativa');
  const totalInput = document.getElementById('valor-estimado');
  const money = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
  const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });
  let quoteValid = false;

  const setActiveMethod = () => {
    const selected = form.querySelector('input[name="modo"]:checked')?.value || 'RETIRADA';
    form.querySelectorAll('[data-method-panel]').forEach((panel) => {
      const active = panel.dataset.methodPanel === selected;
      panel.hidden = !active;
      panel.querySelectorAll('input, select, textarea, button').forEach((control) => {
        control.disabled = !active;
      });
    });
  };
  setActiveMethod();
  form.querySelectorAll('input[name="modo"]').forEach((radio) => {
    radio.addEventListener('change', setActiveMethod);
  });

  const resetQuote = () => {
    quoteValid = false;
    confirmedInput.value = '0';
    totalInput.value = '';
    preview.hidden = true;
  };

  form.querySelectorAll('input[name="modo"], input[name="pagamento_metodo"], #delivery-pickup-address, #delivery-destination-address').forEach((field) => {
    field.addEventListener('change', resetQuote);
    field.addEventListener('input', resetQuote);
  });
  form.querySelectorAll('[data-location-picker]').forEach((picker) => picker.addEventListener('location-confirmed', resetQuote));

  quoteButton?.addEventListener('click', async () => {
    const pickupAddress = document.getElementById('delivery-pickup-address');
    const destinationAddress = document.getElementById('delivery-destination-address');
    const payment = form.elements.namedItem('pagamento_metodo');
    const coords = ['lat_coleta', 'lon_coleta', 'lat_destino', 'lon_destino'];
    const allCoords = coords.every((name) => form.elements.namedItem(name)?.value);
    if (!pickupAddress.value.trim() || !destinationAddress.value.trim() || !allCoords || !payment.value) {
      window.alert('Informe os dois endereços, confirme os pontos no mapa e escolha o pagamento.');
      return;
    }
    quoteButton.disabled = true;
    const original = quoteButton.innerHTML;
    quoteButton.textContent = 'Calculando…';
    resetQuote();
    try {
      const params = new URLSearchParams();
      coords.forEach((name) => params.set(name, form.elements.namedItem(name).value));
      const response = await fetch(`${form.dataset.quoteUrl}?${params}`, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || 'Não foi possível calcular o valor.');
      const quote = payload.quote;
      document.getElementById('quote-total').textContent = money.format(quote.valor_total);
      document.getElementById('quote-distance').textContent = `${number.format(quote.distancia_km)} km (estimados)`;
      document.getElementById('quote-courier-share').textContent = money.format(quote.valor_entregador);
      document.getElementById('quote-operation-fee').textContent = money.format(quote.taxa_operacao);
      document.getElementById('quote-factors').textContent = `${quote.multiplicador_pico.toFixed(2)}× · ${quote.multiplicador_dia.toFixed(2)}× · ${quote.multiplicador_disponibilidade.toFixed(2)}×`;
      document.getElementById('quote-disclaimer').textContent = quote.entregadores_online === 0
        ? `${quote.observacao} A solicitação ficará salva enquanto aguarda um entregador.`
        : quote.observacao;
      totalInput.value = Number(quote.valor_total).toFixed(2);
      confirmedInput.value = '1';
      quoteValid = true;
      preview.hidden = false;
    } catch (error) {
      window.alert(error.message || 'Falha ao calcular a estimativa.');
    } finally {
      quoteButton.disabled = false;
      quoteButton.innerHTML = original;
      if (window.lucide) window.lucide.createIcons();
    }
  });

  form.addEventListener('submit', (event) => {
    const mode = form.querySelector('input[name="modo"]:checked')?.value;
    if (mode === 'ENTREGA' && (!quoteValid || confirmedInput.value !== '1' || !totalInput.value)) {
      event.preventDefault();
      window.alert('Calcule e confirme o valor antes de procurar um entregador.');
    }
    if (mode === 'RETIRADA') {
      const panel = form.querySelector('[data-method-panel="RETIRADA"]');
      const day = panel.querySelector('[name="data_retirada"]')?.value;
      const clock = panel.querySelector('[name="hora_retirada"]')?.value;
      const address = panel.querySelector('[name="local_coleta"]')?.value.trim();
      const lat = panel.querySelector('[name="lat_retirada"]')?.value;
      const lon = panel.querySelector('[name="lon_retirada"]')?.value;
      if (!day || !clock || !address || !lat || !lon) {
        event.preventDefault();
        window.alert('Escolha o dia, o horário e confirme o endereço no mapa.');
      }
    }
  });
})();

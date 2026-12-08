const preview = document.getElementById('decksmith-demos');
const transfer = preview.querySelector('[data-ds-transfer]');
const copyButton = preview.querySelector('[data-ds-copy]');
const transferStatus = preview.querySelector('[data-ds-transfer-status]');
const transferSteps = [
  { name: 'ready', action: 'Copy Browser key', status: 'Copy the Browser key from the Plus to an open slot on the MK.2.' },
  { name: 'draft', action: 'Save and Apply', status: 'Browser is in the MK.2 draft. Choose Save and Apply to finish the example.' },
  { name: 'applied', action: 'Reset example', status: 'Browser is on both Decks. The original key stays on the Plus.' }
];
let transferStep = 0;
copyButton.addEventListener('click', () => {
  transferStep = (transferStep + 1) % transferSteps.length;
  const step = transferSteps[transferStep];
  transfer.dataset.state = step.name;
  copyButton.textContent = step.action;
  transferStatus.textContent = step.status;
});

const search = preview.querySelector('[data-ds-search]');
const resultList = preview.querySelector('[data-ds-results]');
const locate = preview.querySelector('[data-ds-locate]');
const deviceName = preview.querySelector('[data-ds-device-name]');
const devicePage = preview.querySelector('[data-ds-device-page]');
const keyGrid = preview.querySelector('[data-ds-found-grid]');
const knobs = preview.querySelector('[data-ds-found-knobs]');
const findStatus = preview.querySelector('[data-ds-find-status]');
const deckModels = {
  plus: { name: 'Stream Deck +', columns: 4, count: 8 },
  mk2: { name: 'Stream Deck MK.2', columns: 5, count: 15 }
};
const controls = [
  { label: 'System volume', deck: 'plus', page: 'Home', type: 'Dial', index: 1 },
  { label: 'Volume up', deck: 'mk2', page: 'Media', type: 'Key', index: 4 },
  { label: 'Browser', deck: 'plus', page: 'Home', type: 'Key', index: 2 },
  { label: 'GPU usage', deck: 'mk2', page: 'System', type: 'Key', index: 11 }
];
let foundControl;

function showControl(control, highlight = false) {
  const model = deckModels[control.deck];
  deviceName.textContent = model.name;
  devicePage.textContent = control.page;
  keyGrid.style.setProperty('--columns', model.columns);
  keyGrid.replaceChildren(...Array.from({ length: model.count }, (_, index) => {
    const key = document.createElement('span');
    const targeted = highlight && control.type === 'Key' && index + 1 === control.index;
    key.className = targeted ? 'ds-key ds-found-target' : 'ds-key';
    key.textContent = targeted ? String(control.index) : '';
    return key;
  }));
  knobs.style.display = control.deck === 'plus' ? '' : 'none';
  Array.from(knobs.children).forEach((dial, index) => {
    dial.classList.toggle('ds-found-target', highlight && control.type === 'Dial' && index + 1 === control.index);
  });
  findStatus.textContent = highlight
    ? `${control.type} ${control.index} highlighted on ${model.name}.`
    : `${control.label} · ${control.type} ${control.index}`;
}

function renderResults() {
  const query = search.value.trim().toLowerCase();
  const matches = controls.filter((control) =>
    `${control.label} ${control.page} ${deckModels[control.deck].name} ${control.type} ${control.index}`.toLowerCase().includes(query)
  );
  foundControl = matches[0];
  locate.disabled = !foundControl;
  resultList.replaceChildren();
  if (!foundControl) {
    const empty = document.createElement('p');
    empty.className = 'ds-empty-results';
    empty.textContent = 'No matching sample controls.';
    resultList.append(empty);
    showControl(controls[0]);
    findStatus.textContent = 'Try “volume”, “browser”, or “GPU”.';
    return;
  }
  for (const control of matches) {
    const result = document.createElement('button');
    const name = document.createElement('span');
    const meta = document.createElement('span');
    result.type = 'button';
    result.className = 'ds-result';
    name.className = 'ds-result-label';
    meta.className = 'ds-result-meta';
    name.textContent = control.label;
    meta.textContent = `${control.deck === 'plus' ? 'Plus' : 'MK.2'} · ${control.page}`;
    result.append(name, meta);
    result.setAttribute('aria-pressed', String(control === foundControl));
    result.addEventListener('click', () => {
      foundControl = control;
      Array.from(resultList.children).forEach((button) => button.setAttribute('aria-pressed', String(button === result)));
      showControl(control);
    });
    resultList.append(result);
  }
  showControl(foundControl);
}

search.addEventListener('input', renderResults);
locate.addEventListener('click', () => { if (foundControl) showControl(foundControl, true); });
renderResults();

const meter = preview.querySelector('[data-ds-meter]');
const styleButtons = Array.from(preview.querySelectorAll('[data-ds-style]'));
const meterStatus = preview.querySelector('[data-ds-meter-status]');
const sampleVolume = preview.querySelector('[data-ds-volume]');
const volumeLabel = preview.querySelector('[data-ds-volume-label]');
const meterValue = preview.querySelector('[data-ds-meter-value]');
const meterDescriptions = {
  dual: 'Inner arc shows volume. Outer arc shows audio activity.',
  single: 'The arc shows audio activity. The number shows volume.',
  classic: 'The bar shows audio activity. The number shows volume.'
};
styleButtons.forEach((button) => button.addEventListener('click', () => {
  meter.dataset.style = button.dataset.dsStyle;
  meterStatus.textContent = meterDescriptions[button.dataset.dsStyle];
  styleButtons.forEach((option) => option.setAttribute('aria-pressed', String(option === button)));
}));
sampleVolume.addEventListener('input', () => {
  const value = Number(sampleVolume.value);
  const label = `${value}%`;
  meter.style.setProperty('--ds-volume-angle', `${value * 1.8}deg`);
  meterValue.textContent = label;
  volumeLabel.textContent = label;
  sampleVolume.setAttribute('aria-valuetext', label);
});

(() => {
  'use strict';
  const profiles = {
    early: 'The record captures the noisy sensor reading before a downstream change.',
    late: 'The record comes after the change, so it can repeat the same error as the message.',
    mixed: 'Each event has an equal chance of an early or late record.',
    lossy: 'The simulation drops 40% of records and 25% of the remaining samples.',
    absent: 'Without a record, both rules fall back to the same motion check.',
    spike: 'Each eligible layer has a 25% chance of a single error in an early record.',
    combined: 'Records mix early and late capture with a possible error in one sample.'
  };
  const tests = [
    ['Separate reading', 95],
    ['Copied reading', 90],
    ['Shared bias', 80],
    ['Extra radio loss', 85]
  ];
  const get = id => document.getElementById(id);
  const profile = get('recordProfile');
  const runs = [...document.querySelectorAll('[data-run]')];
  const count = value => value.toLocaleString('en-US');
  const pct = fraction => (fraction * 100).toFixed(2) + '%';
  const scores = get('recordScores');
  const labels = ['Original rule', 'Quality check'];
  let run = 'confirm';

  // Keep the bars in place so a new selection transitions from the previous scores.
  scores.innerHTML = tests.map(([title, minimum]) => `
    <div class="vt-test">
      <div>${title}<span>F1 ≥ ${minimum}%</span></div>
      <div class="vt-track" style="--threshold:${minimum}%" aria-hidden="true"><i></i><i></i></div>
      <div class="vt-values">${labels.map(name => `<div><span class="sr">${name} </span><b></b></div>`).join('')}</div>
    </div>`).join('') + `
    <div class="vt-flags"><span>False flags on copied readings<small>Target below 100 per 1,800 benign windows</small></span>
      <span class="vt-flagcounts"><span class="vt-original"><span class="sr">Original rule </span><b></b></span>
      <span class="vt-quality"><span class="sr">Quality check </span><b></b></span></span>
    </div>`;

  function render() {
    const { prior, quality } = window.VTValidation[run][profile.value];
    const passed = quality.scores.filter(([, met]) => met).length;
    const pair = [prior, quality];
    scores.querySelectorAll('.vt-test').forEach((row, idx) => {
      pair.forEach((rule, i) => {
        const [score, met] = rule.scores[idx];
        row.querySelectorAll('.vt-track i')[i].style.transform = `scaleX(${score})`;
        const value = row.querySelectorAll('b')[i];
        value.textContent = pct(score);
        value.setAttribute('aria-label', pct(score) + (met ? ', met target' : ', below target'));
      });
    });
    scores.querySelectorAll('.vt-flagcounts b').forEach((node, i) => {
      node.textContent = count(pair[i].scores[4][0]);
    });
    get('profileExplanation').textContent = profiles[profile.value];
    get('gateSummary').textContent = `Quality check met ${passed} of 5 targets`;
    const diff = quality.tp - prior.tp;
    get('recordDelta').textContent = diff
      ? `With a separate sender reading, the quality check detected ${count(Math.abs(diff))} ${diff > 0 ? 'more' : 'fewer'} suspicious events out of 1,200. False flags ${quality.fp === prior.fp ? 'stayed at ' + prior.fp : (quality.fp > prior.fp ? 'rose' : 'fell') + ' from ' + prior.fp + ' to ' + quality.fp}.`
      : `With a separate sender reading, both rules detected ${count(prior.tp)} of 1,200 suspicious events. The original rule raised ${prior.fp} false flags and the quality check raised ${quality.fp}.`;
    get('queueSummary').innerHTML = `
      <table aria-label="Review workload with a separate sender reading">
        <thead><tr><th scope="col">Workload</th><th scope="col">Original</th><th scope="col">Quality</th></tr></thead>
        <tbody>${[['Review events', 'review_events'], ['Cases opened', 'cases']].map(([label, field]) =>
          `<tr><th scope="row">${label}</th><td>${count(prior[field])}</td><td>${count(quality[field])}</td></tr>`
        ).join('')}</tbody>
      </table>`;
  }

  profile.addEventListener('change', render);
  runs.forEach(button => button.addEventListener('click', () => {
    run = button.dataset.run;
    runs.forEach(b => b.setAttribute('aria-pressed', String(b === button)));
    render();
  }));
  render();
})();

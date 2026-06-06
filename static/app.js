/* ── Timer ────────────────────────────────────────────── */
function startTimer(totalSeconds) {
  const bar     = document.getElementById('timer-bar');
  const display = document.getElementById('timer-display');
  if (!bar || !display) return;

  let remaining = totalSeconds;

  function tick() {
    const m = Math.floor(remaining / 60);
    const s = remaining % 60;
    display.textContent =
      String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');

    if (remaining <= 30) {
      bar.className = 'timer-bar danger';
    } else if (remaining <= 120) {
      bar.className = 'timer-bar warning';
    }

    if (remaining <= 0) {
      document.getElementById('test-form').submit();
      return;
    }
    remaining--;
  }

  tick();
  setInterval(tick, 1000);
}

/* ── MCQ option highlight ─────────────────────────────── */
document.addEventListener('change', function (e) {
  if (e.target.type !== 'radio') return;
  const card = e.target.closest('.question-card');
  if (!card) return;
  card.querySelectorAll('.option-label').forEach(l => l.classList.remove('selected'));
  e.target.closest('.option-label').classList.add('selected');
  updateProgress();
});

/* ── Fill inputs ─────────────────────────────────────── */
document.addEventListener('input', function (e) {
  if (e.target.classList.contains('fill-input')) updateProgress();
});

/* ── Progress / unanswered warning ───────────────────── */
function countAnswered() {
  const cards = document.querySelectorAll('.question-card');
  let answered = 0;
  cards.forEach(card => {
    const radios = card.querySelectorAll('input[type=radio]');
    const fill   = card.querySelector('.fill-input');
    if (radios.length > 0) {
      if ([...radios].some(r => r.checked)) answered++;
    } else if (fill) {
      if (fill.value.trim() !== '') answered++;
    }
  });
  return answered;
}

function updateProgress() {
  const total    = document.querySelectorAll('.question-card').length;
  const answered = countAnswered();
  const warn     = document.getElementById('unanswered-warn');
  if (warn) {
    const left = total - answered;
    warn.textContent = left === 0
      ? '✔ All questions answered'
      : left + ' question' + (left > 1 ? 's' : '') + ' unanswered';
    warn.style.color = left === 0 ? 'var(--success)' : 'var(--warning)';
  }
}

/* ── Submit confirmation ─────────────────────────────── */
function confirmSubmit() {
  const total    = document.querySelectorAll('.question-card').length;
  const answered = countAnswered();
  const left     = total - answered;
  const msg      = left > 0
    ? left + ' question(s) are unanswered. Submit anyway?'
    : 'Submit the test?';
  if (window.confirm(msg)) {
    document.getElementById('test-form').submit();
  }
}

/* ── MCQ type toggle in input form ───────────────────── */
function toggleType() {
  const type     = document.querySelector('input[name="type"]:checked');
  const mcqOpts  = document.getElementById('mcq-options');
  if (!type || !mcqOpts) return;
  mcqOpts.style.display = type.value === 'mcq' ? '' : 'none';
}

document.addEventListener('DOMContentLoaded', function () {
  // input page type toggle
  document.querySelectorAll('input[name="type"]').forEach(r =>
    r.addEventListener('change', toggleType)
  );
  toggleType();

  // test page initial progress count
  if (document.getElementById('unanswered-warn')) updateProgress();
});

const form = document.querySelector('#form');
const status = document.querySelector('#status');

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = form.querySelector('button');
  button.disabled = true;
  status.textContent = '';
  status.className = '';
  try {
    const res = await fetch('/api/waitlist', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ email: form.email.value }),
    });
    const data = await res.json();
    status.textContent = data.message ?? data.error;
    status.className = res.ok ? 'ok' : 'error';
    if (res.ok) form.reset();
  } catch {
    status.textContent = 'Could not reach the server. Try again.';
    status.className = 'error';
  } finally {
    button.disabled = false;
  }
});

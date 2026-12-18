// The hero ticket: Approve and Reject change this page only. Nothing is sent anywhere.
(function () {
  var ticket = document.getElementById('ticket');
  if (!ticket) return;
  var badge = document.getElementById('ticket-badge');
  var actions = document.getElementById('ticket-actions');
  var outcome = document.getElementById('ticket-outcome');
  var text = document.getElementById('outcome-text');
  var count = document.getElementById('ticket-count');
  var live = document.getElementById('ticket-live');
  var reset = document.getElementById('ticket-reset');

  var copy = {
    approved: '<strong>In your ÖBB cart.</strong> The agent says: “It\u2019s in your ÖBB cart for Max Mustermann, 69 euros 40. You pay on ÖBB\u2019s page.”',
    rejected: '<strong>Rejected.</strong> The agent is told no, and nothing goes into the cart.'
  };

  function set(state) {
    ticket.setAttribute('data-state', state);
    badge.textContent = state;
    var open = state === 'waiting';
    actions.hidden = !open;
    outcome.hidden = open;
    count.textContent = open ? '(1)' : '';
    if (!open) {
      text.innerHTML = copy[state];
      live.textContent = text.textContent;
      reset.focus({ preventScroll: true });
    } else {
      live.textContent = 'Ticket waiting for approval.';
      actions.querySelector('button').focus({ preventScroll: true });
    }
  }

  actions.addEventListener('click', function (e) {
    var b = e.target.closest('[data-decide]');
    if (b) set(b.getAttribute('data-decide'));
  });
  reset.addEventListener('click', function () { set('waiting'); });
})();

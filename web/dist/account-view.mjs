import { AccountError, accountRequest, accountSession, openAccountData } from './account-data.mjs?v=20261210-credenciais';
import { REGIONS } from './model.mjs';

const $ = id => document.getElementById(id);
const sessionChannel = typeof BroadcastChannel === 'function' ? new BroadcastChannel('bsbora-account') : null;

function bindCredentialChanges(dialog, getUser, updateUser) {
  const choices = [...dialog.querySelectorAll('.account-options button')];
  const forms = [...dialog.querySelectorAll('[data-account-change]')];
  const feedback = $('account-dialog-status'), error = $('account-dialog-error'), logout = $('account-logout');

  function selectForm(id) {
    for (const button of choices) button.setAttribute('aria-expanded', String(button.getAttribute('aria-controls') === id));
    for (const form of forms) {
      form.hidden = form.id !== id;
      if (form.hidden) form.reset();
    }
  }
  function showFeedback(message = '') {
    feedback.textContent = message;
    feedback.hidden = !message;
  }
  function showError(message = '') {
    error.textContent = message;
    error.hidden = !message;
    if (message && dialog.open) error.focus();
  }
  async function save(path, body) {
    const request = () => accountRequest(path, { body, timeout: 50000 });
    try {
      return await request();
    } catch (failure) {
      if (failure.status !== 401) throw failure;
      const { user } = await accountSession();
      if (user?.id !== body.user_id) throw failure;
      return request();
    }
  }

  for (const button of choices) {
    button.addEventListener('click', () => {
      const id = button.getAttribute('aria-controls');
      const form = $(id);
      const opening = form.hidden;
      selectForm(opening ? id : null);
      showFeedback();
      showError();
      if (opening) form.querySelector('input').focus();
    });
  }
  for (const form of forms) {
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (logout.disabled || form.hidden || !getUser()) return;
      showFeedback();
      showError();
      const path = form.dataset.accountChange;
      const body = { user_id: getUser().id, ...Object.fromEntries(new FormData(form)) };
      if (path === 'password' && body.password !== $('account-password-confirmation').value) {
        showError('A confirmação deve ser igual à nova senha.');
        return;
      }
      const submit = form.querySelector('[type=submit]');
      for (const button of [...choices, submit, logout]) button.disabled = true;
      form.setAttribute('aria-busy', 'true');
      showFeedback(path === 'email' ? 'Solicitando a confirmação…' : 'Alterando sua senha…');
      let changed = false;
      try {
        const { user } = await save(path, body);
        updateUser(user);
        selectForm(null);
        changed = true;
        showFeedback(path === 'email'
          ? 'Pedido de troca enviado. Abra os links de confirmação recebidos por e-mail para concluir.'
          : 'Senha atualizada. Use a nova senha no próximo acesso.');
      } catch (failure) {
        showFeedback();
        showError(failure instanceof AccountError ? failure.message : 'Não foi possível concluir a alteração. Tente novamente.');
      } finally {
        if (path === 'password') $('account-current-password').value = '';
        form.removeAttribute('aria-busy');
        for (const button of [...choices, submit, logout]) button.disabled = false;
        if (changed && dialog.open) choices.find(button => button.getAttribute('aria-controls') === form.id).focus();
      }
    });
  }
  dialog.addEventListener('close', () => {
    selectForm(null);
    showError();
    showFeedback();
  });
  return showFeedback;
}

export function chooseAccount(scope) {
  const page = $('access-page'), workspace = $('app-workspace'), form = $('access-form');
  const title = $('access-title'), status = $('access-status'), error = $('access-error'), retry = $('access-retry');
  const guest = $('access-guest'), mode = $('access-mode'), submit = $('access-submit');
  const password = $('access-password'), submitIcon = submit.querySelector('.icon');
  const profileFields = $('access-profile'), region = $('access-origin');
  const demoHint = $('access-demo-hint');
  const syncMessage = $('account-sync-text'), syncRetry = $('account-sync-retry');
  let signingUp = false, entered = false, busy = false, user, data, signupOptions;
  const accountDialog = $('account-dialog');
  const logoutLabel = $('account-logout-label');
  function updateUser(current) {
    user = current;
    $('account-email').textContent = current?.email ?? '';
  }
  const showAccountFeedback = bindCredentialChanges(accountDialog, () => user, updateUser);
  region.append(...[...REGIONS].sort((a, b) => a.localeCompare(b, 'pt-BR')).map(region => new Option(region, region)));
  for (const element of [region, ...region.labels]) {
    element.addEventListener('pointerdown', () => region.classList.add('pointer-focus'));
  }
  region.addEventListener('blur', () => region.classList.remove('pointer-focus'));

  function showError(message) {
    error.textContent = message;
    error.hidden = !message;
    if (message) error.focus();
  }
  function showStatus(message) {
    status.textContent = message;
    status.hidden = !message;
  }
  function setMode(create, focus = true) {
    signingUp = create;
    title.textContent = create ? 'Crie sua conta' : 'Entre no BsBora';
    $('access-intro').textContent = create ? 'Guarde seus rolês, retome conversas e mantenha suas preferências.'
      : 'Entre na sua conta para guardar suas conversas e preferências de passeio.';
    submit.replaceChildren(create ? 'Criar conta' : 'Entrar', submitIcon);
    mode.textContent = create ? 'Entrar' : 'Criar conta';
    $('access-switch-label').textContent = create ? 'Já tem conta?' : 'Primeira vez por aqui?';
    password.autocomplete = create ? 'new-password' : 'current-password';
    password.minLength = create ? 8 : 1;
    profileFields.hidden = profileFields.disabled = !create;
    demoHint.hidden = true;
    $('access-password-hint').hidden = !create;
    if (focus) title.focus();
  }
  function updateSync({ error: failure, pending }) {
    $('account-sync').hidden = !pending;
    $('account-sync').classList.toggle('account-sync-error', Boolean(failure));
    syncRetry.hidden = !failure || failure.status === 409;
    syncMessage.textContent = failure?.status === 409 || failure?.status === 401 ? failure.message
      : failure ? 'Algumas mudanças ainda precisam ser salvas. Tente sincronizar novamente.'
        : pending ? 'Salvando alterações na sua conta…' : '';
  }

  const callback = new URLSearchParams(location.hash.slice(1));
  const confirmed = callback.has('access_token') && ['signup', 'email'].includes(callback.get('type'));
  const emailChanged = callback.has('access_token') && callback.get('type') === 'email_change';
  const emailPartiallyConfirmed = callback.has('sb') && callback.has('message');
  const emailChangeFeedback = emailChanged ? 'Confirmação concluída. Confira abaixo o e-mail da sua conta.'
    : emailPartiallyConfirmed ? 'Para concluir a troca, abra o link enviado ao outro endereço de e-mail.' : '';
  const invalidLink = callback.has('error_code');
  const invalidLinkMessage = 'O link de confirmação expirou ou já foi usado. Confira seu e-mail e tente novamente.';
  if (callback.has('access_token') || invalidLink || emailPartiallyConfirmed) history.replaceState(null, '', location.pathname + location.search);
  page.hidden = false;
  document.title = 'Entrar · BsBora';

  return new Promise(resolve => {
    function enter(current, storage, { moveFocus = false } = {}) {
      if (entered) return;
      updateUser(current);
      data = storage;
      entered = true;
      form.reset();
      page.hidden = true;
      workspace.hidden = false;
      document.title = 'BsBora · Guia de passeios em Brasília';
      $('account-button-label').textContent = user ? 'Minha conta' : 'Entrar';
      $('account-button').setAttribute('aria-label', $('account-button-label').textContent);
      $('account-button').hidden = false;
      if (moveFocus) $('page-title').focus({ preventScroll: true });
      if (user && (emailChangeFeedback || invalidLink)) {
        showAccountFeedback(invalidLink ? invalidLinkMessage : emailChangeFeedback);
        accountDialog.showModal();
      }
      resolve({ user, data });
    }

    async function open(current, options) {
      if (!current) {
        showStatus(emailChanged ? 'E-mail atualizado. Entre com o novo endereço.'
          : confirmed ? 'E-mail confirmado. Entre com seus dados para continuar.' : emailChangeFeedback);
        if (invalidLink) showError(invalidLinkMessage);
        form.hidden = $('access-switch').hidden = false;
        return;
      }
      showStatus('Carregando seus dados…');
      const storage = await openAccountData(current, scope, updateSync);
      enter(current, storage, options);
    }

    async function restore() {
      if (busy || entered) return;
      busy = true;
      retry.hidden = true;
      form.hidden = $('access-switch').hidden = true;
      showError('');
      showStatus('Verificando sua sessão…');
      try {
        const session = await accountSession();
        if (!entered) await open(session.user);
      } catch (failure) {
        if (entered) return;
        showStatus('');
        showError(failure.message || 'Não foi possível acessar sua conta. Tente novamente.');
        retry.hidden = false;
        form.hidden = $('access-switch').hidden = false;
      } finally {
        busy = false;
      }
    }

    retry.addEventListener('click', restore);
    guest.addEventListener('click', () => enter(null, null, { moveFocus: true }));
    mode.addEventListener('click', async () => {
      showStatus('');
      showError('');
      password.value = '';
      setMode(!signingUp);
      if (!signingUp) return;
      signupOptions ??= accountRequest('signup-options', { method: 'GET' }).catch(() => null);
      const options = await signupOptions;
      if (signingUp && options?.emailConfirmationRequired === false) demoHint.hidden = false;
    });
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (busy || entered) return;
      busy = true;
      submit.disabled = mode.disabled = guest.disabled = retry.disabled = true;
      form.setAttribute('aria-busy', 'true');
      showError('');
      showStatus(signingUp ? 'Criando sua conta…' : 'Entrando na sua conta…');
      const credentials = { email: $('access-email').value.trim(), password: password.value };
      if (signingUp) Object.assign(credentials, { name: $('access-name').value.trim(), origin: region.value });
      try {
        const { user: current } = await accountRequest(signingUp ? 'signup' : 'login', { body: credentials });
        if (current) {
          sessionChannel?.postMessage(current.id);
          await open(current, { moveFocus: true });
        } else {
          setMode(false);
          showStatus('Confira sua caixa de entrada. Após confirmar o e-mail, volte aqui para entrar.');
        }
      } catch (failure) {
        showStatus('');
        showError(failure instanceof TypeError || failure.name === 'TimeoutError'
          ? 'Não foi possível conectar à sua conta. Tente novamente.' : failure.message);
      } finally {
        password.value = '';
        submit.disabled = mode.disabled = guest.disabled = retry.disabled = false;
        form.removeAttribute('aria-busy');
        busy = false;
      }
    });

    $('account-button').addEventListener('click', async () => {
      if (!user) return location.reload();
      accountDialog.showModal();
      try {
        const { user: current } = await accountSession();
        if (current?.id === user.id) updateUser(current);
      } catch {
        // O endereço da sessão anterior continua visível se a atualização falhar.
      }
    });
    accountDialog.querySelector('[data-action=close]').addEventListener('click', () => accountDialog.close());
    $('account-logout').addEventListener('click', async event => {
      const button = event.currentTarget, message = $('account-dialog-status');
      const exitingAfterFailure = button.dataset.discard === 'true';
      button.disabled = true;
      message.hidden = false;
      message.textContent = 'Encerrando sua sessão…';
      try {
        if (!exitingAfterFailure && !(await data.flush())) {
          message.textContent = 'Há mudanças pendentes. Feche esta janela para tentar salvar ou saia agora para descartá-las.';
          button.dataset.discard = 'true';
          logoutLabel.textContent = 'Sair sem salvar';
          return;
        }
        await accountRequest('logout');
        sessionChannel?.postMessage(null);
        window.removeEventListener('beforeunload', guardPending);
        location.reload();
      } catch {
        message.textContent = 'Não foi possível sair agora. Tente novamente.';
      } finally {
        button.disabled = false;
      }
    });
    accountDialog.addEventListener('close', () => {
      delete $('account-logout').dataset.discard;
      logoutLabel.textContent = 'Sair da conta';
    });
    syncRetry.addEventListener('click', () => data?.flush());
    window.addEventListener('online', () => data?.flush());
    function guardPending(event) {
      if (!data?.pending) return;
      event.preventDefault();
      event.returnValue = true;
    }
    window.addEventListener('beforeunload', guardPending);
    sessionChannel?.addEventListener('message', event => {
      if (!user || event.data === user.id) return;
      window.removeEventListener('beforeunload', guardPending);
      workspace.hidden = true;
      location.reload();
    });
    restore();
  });
}

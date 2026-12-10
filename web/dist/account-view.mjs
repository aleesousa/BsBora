import { accountRequest, accountSession, openAccountData } from './account-data.mjs';
import { REGIONS } from './model.mjs';

const $ = id => document.getElementById(id);
const sessionChannel = typeof BroadcastChannel === 'function' ? new BroadcastChannel('bsbora-account') : null;

export function chooseAccount(scope) {
  const page = $('access-page'), workspace = $('app-workspace'), form = $('access-form');
  const title = $('access-title'), status = $('access-status'), error = $('access-error'), retry = $('access-retry');
  const guest = $('access-guest'), mode = $('access-mode'), submit = $('access-submit');
  const password = $('access-password'), submitIcon = submit.querySelector('.icon');
  const profileFields = $('access-profile'), region = $('access-origin');
  const demoHint = $('access-demo-hint');
  const syncMessage = $('account-sync-text'), syncRetry = $('account-sync-retry');
  let signingUp = false, entered = false, busy = false, user, data, signupOptions;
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
  const invalidLink = callback.has('error_code');
  if (callback.has('access_token') || invalidLink) history.replaceState(null, '', location.pathname + location.search);
  page.hidden = false;
  document.title = 'Entrar · BsBora';

  return new Promise(resolve => {
    function enter(current = null, storage = null) {
      if (entered) return;
      user = current;
      data = storage;
      entered = true;
      form.reset();
      page.hidden = true;
      workspace.hidden = false;
      document.title = 'BsBora · Guia de passeios em Brasília';
      $('account-button-label').textContent = user ? 'Minha conta' : 'Entrar';
      $('account-button').setAttribute('aria-label', $('account-button-label').textContent);
      $('account-button').hidden = false;
      $('page-title').focus({ preventScroll: true });
      resolve({ user, data });
    }

    async function open(current) {
      if (!current) {
        showStatus(confirmed ? 'E-mail confirmado. Entre com seus dados para continuar.' : '');
        if (invalidLink) showError('O link de confirmação expirou ou já foi usado. Confira seu e-mail e tente novamente.');
        form.hidden = $('access-switch').hidden = false;
        return;
      }
      showStatus('Carregando seus dados…');
      const storage = await openAccountData(current, scope, updateSync);
      enter(current, storage);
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
    guest.addEventListener('click', () => enter());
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
          await open(current);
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

    $('account-button').addEventListener('click', () => {
      if (!user) return location.reload();
      $('account-email').textContent = user.email;
      $('account-dialog').showModal();
    });
    $('account-dialog').querySelector('[data-action=close]').addEventListener('click', () => $('account-dialog').close());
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
          button.textContent = 'Sair sem salvar';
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
    $('account-dialog').addEventListener('close', () => {
      $('account-dialog-status').hidden = true;
      delete $('account-logout').dataset.discard;
      $('account-logout').textContent = 'Sair da conta';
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

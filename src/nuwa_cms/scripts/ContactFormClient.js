(() => {
    class ContactFormClient {
        static _turnstile;

        constructor(form) {
            this.form = form;
            this.submit = form.querySelector('button[type="submit"]');
            this.status = form.querySelector('[role="status"]');
            this.challenge = form.querySelector('[data-contact-challenge]');
            this.widget = null;
            this.token = null;
            this.loading = false;
            this.sending = false;

            form.addEventListener('submit', event => this._send(event));
            form.closest('details').addEventListener('toggle', event => {
                if (event.currentTarget.open) {
                    this._initialize();
                }
            });
        }

        static _loadTurnstile() {
            if (window.turnstile) {
                return Promise.resolve(window.turnstile);
            }

            if (!this._turnstile) {
                this._turnstile = new Promise((resolve, reject) => {
                    const script = document.createElement('script');
                    script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
                    script.async = true;
                    script.onload = () => {
                        if (!window.turnstile) {
                            script.onerror();
                            return;
                        }

                        window.turnstile.ready(() => resolve(window.turnstile));
                    };
                    script.onerror = () => {
                        this._turnstile = null;
                        script.remove();
                        reject(new Error('Turnstile unavailable'));
                    };
                    document.head.append(script);
                });
            }

            return this._turnstile;
        }

        _message(key) {
            this.status.textContent = key ? this.form.dataset[key] : '';
        }

        _setToken(token) {
            this.token = token;
            this.submit.disabled = !token || this.sending;
        }

        async _initialize() {
            if (this.loading || this.widget !== null) {
                return;
            }

            this.loading = true;
            this._message('loading');
            try {
                const response = await fetch(this.form.action, {cache: 'no-store'});
                if (!response.ok) {
                    throw new Error('Contact form unavailable');
                }
                const {siteKey, action} = await response.json();
                const turnstile = await ContactFormClient._loadTurnstile();

                this._message('');
                this.widget = turnstile.render(this.challenge, {
                    sitekey: siteKey,
                    action,
                    language: this.form.dataset.challengeLanguage,
                    size: this.challenge.clientWidth >= 300 ? 'flexible' : 'compact',
                    'response-field': false,
                    callback: token => {
                        this._setToken(token);
                        if (this.status.textContent === this.form.dataset.challengeError) {
                            this._message('');
                        }
                    },
                    'expired-callback': () => this._setToken(null),
                    'error-callback': () => {
                        this._setToken(null);
                        this._message('challengeError');
                    },
                });
            } catch (_error) {
                this._message('unavailable');
            } finally {
                this.loading = false;
            }
        }

        async _send(event) {
            event.preventDefault();
            if (!this.token || this.sending || !this.form.reportValidity()) {
                return;
            }

            this.sending = true;
            this.submit.disabled = true;
            this._message('sending');
            const data = Object.fromEntries(new FormData(this.form));
            data.token = this.token;

            try {
                const response = await fetch(this.form.action, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(data),
                });

                if (response.ok && (await response.json()).accepted === true) {
                    this.form.reset();
                    this._message('success');
                } else {
                    this._message(response.status === 403 ? 'challengeError' : 'failure');
                }
            } catch (_error) {
                this._message('failure');
            } finally {
                this.sending = false;
                this._setToken(null);
                window.turnstile.reset(this.widget);
            }
        }
    }

    for (const form of document.querySelectorAll('[data-nuwa-contact-form]')) {
        new ContactFormClient(form);
    }
})();

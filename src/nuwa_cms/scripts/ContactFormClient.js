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
            if (this._turnstile) {
                return this._turnstile;
            }
            if (window.turnstile) {
                return Promise.resolve(window.turnstile);
            }

            this._turnstile = new Promise((resolve, reject) => {
                const script = document.createElement('script');
                const callbackName = 'nuwaContactFormTurnstileLoaded';
                let timer;

                const finish = error => {
                    clearTimeout(timer);
                    delete window[callbackName];
                    script.onerror = null;

                    if (error) {
                        this._turnstile = null;
                        script.remove();
                        reject(error);
                        return;
                    }

                    resolve(window.turnstile);
                };

                window[callbackName] = () => finish(window.turnstile ? null : new Error('Turnstile unavailable'));
                script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit&onload=' + callbackName;
                script.async = true;
                script.onerror = () => finish(new Error('Turnstile unavailable'));
                timer = setTimeout(() => finish(new Error('Turnstile load timed out')), 15000);
                document.head.append(script);
            });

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
            data.sourcePath = window.location.pathname;

            try {
                const response = await fetch(this.form.action, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(data),
                });

                const result = response.headers.get('Content-Type')?.includes('application/json')
                    ? await response.json() : null;
                if (response.ok && result?.accepted === true) {
                    this.form.reset();
                    this._message('success');
                } else {
                    this._message(response.status === 403 ? 'challengeError' : 'failure');

                    const diagnostic = result?.diagnostic;
                    if (typeof diagnostic === 'string' && /^(SMTP|CONTACT)_[A-Z_]+(?:_[0-9]{3})?$/.test(diagnostic)) {
                        this.status.textContent += ' (' + diagnostic + ')';
                    }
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

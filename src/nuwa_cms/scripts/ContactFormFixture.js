class SMTPFixture {
    constructor({port = 587, mechanism = 'LOGIN', startTLS = true, reject = false} = {}) {
        this.port = port;
        this.mechanism = mechanism;
        this.startTLS = startTLS;
        this.reject = reject;
        this.commands = [];
        this.messages = [];
        this.sockets = 0;
    }

    connect(address, options) {
        assert.equal(address.hostname, 'smtp.example.com');
        assert.equal(address.port, this.port);
        assert.equal(options.secureTransport, this.port === 465 ? 'on' : 'starttls');
        this.sockets++;

        return this._socket(this.port === 465, true);
    }

    _socket(secure, greeting) {
        const fixture = this;
        let controller;
        let pending = 'command';
        const reply = text => {
            const middle = Math.floor(text.length / 2);
            for (const part of [text.slice(0, middle), text.slice(middle)]) {
                controller.enqueue(new TextEncoder().encode(part));
            }
        };

        const readable = new ReadableStream({start(stream) {
            controller = stream;
            if (greeting) {
                reply('220 smtp.example.com ready\r\n');
            }
        }});

        const writable = new WritableStream({write(bytes) {
            const command = new TextDecoder().decode(bytes);
            fixture.commands.push({secure, command});

            if (pending === 'username') {
                assert.equal(atob(command.trim()), 'sender@example.com');
                pending = 'password';
                return reply('334 password\r\n');
            }

            if (pending === 'password') {
                assert.equal(atob(command.trim()), 'fixture-password');
                pending = 'command';
                return reply('235 authenticated\r\n');
            }

            if (pending === 'data') {
                pending = 'command';
                if (fixture.reject) {
                    return reply('550 delivery refused\r\n');
                }
                fixture.messages.push(command);
                return reply('250 accepted\r\n');
            }

            if (command.startsWith('EHLO ')) {
                return reply('250-smtp.example.com\r\n' +
                    (secure ? '250 AUTH ' + fixture.mechanism :
                        fixture.startTLS ? '250 STARTTLS' : '250 SIZE 40000') + '\r\n');
            }

            if (command === 'STARTTLS\r\n') {
                assert.equal(secure, false);
                return reply('220 start TLS\r\n');
            }

            assert.equal(secure, true, 'Credentials and mail must use TLS');
            if (command === 'AUTH LOGIN\r\n') {
                pending = 'username';
                return reply('334 username\r\n');
            }
            if (command.startsWith('AUTH PLAIN ')) {
                assert.equal(atob(command.split(' ')[2].trim()), '\0sender@example.com\0fixture-password');
                return reply('235 authenticated\r\n');
            }
            if (command === 'DATA\r\n') {
                pending = 'data';
                return reply('354 send message\r\n');
            }
            if (/^(MAIL FROM|RCPT TO):/.test(command)) {
                return reply('250 ok\r\n');
            }

            throw new Error('Unexpected SMTP command');
        }});

        return {
            readable, writable, opened: Promise.resolve(), closed: Promise.resolve(),
            startTls() {
                assert.equal(secure, false);
                return fixture._socket(true, false);
            },
            close() {
                controller.close();
                return Promise.resolve();
            },
        };
    }
}


class ContactScenario {
    constructor(options = {}) {
        this.smtp = new SMTPFixture(options);
        this.mailProfile = options.mailProfile || {};
        this.env = {
            CONTACT_TURNSTILE_SITE_KEY: 'fixture-sitekey',
            CONTACT_TURNSTILE_SECRET: 'fixture-secret',
            CONTACT_HOSTNAMES: 'www.example.com',
            CONTACT_SMTP_HOST: 'smtp.example.com',
            CONTACT_SMTP_PORT: String(this.smtp.port),
            CONTACT_SMTP_USERNAME: 'sender@example.com',
            CONTACT_SMTP_PASSWORD: 'fixture-password',
            CONTACT_SMTP_FROM: 'sender@example.com',
            CONTACT_SMTP_TO: 'contact@example.com',
        };
        this.verified = new Set();
        this.hostname = 'www.example.com';
        this.payload = {name: '王小明', email: 'reader@example.net', company: 'Example', phone: '0912345678',
                        message: '請問如何導入 AI？\n.Bcc: attacker@example.net', token: 'fresh-token'};
    }

    async verify(url, {body}) {
        assert.equal(url, 'https://challenges.cloudflare.com/turnstile/v0/siteverify');
        assert.equal(body.get('secret'), 'fixture-secret');
        const token = body.get('response');
        const success = token !== 'invalid' && !this.verified.has(token);
        this.verified.add(token);

        return Response.json({success,
            action: token === 'wrong-action' ? 'login' : 'contact',
            hostname: token === 'wrong-host' ? 'elsewhere.example.com' : this.hostname});
    }

    request(method = 'POST', changes = {}, {host = 'www.example.com', origin = 'https://www.example.com', referrer, raw} = {}) {
        const handler = new ContactFormHandler(this.env, this.smtp.connect.bind(this.smtp), {verifyFetch: this.verify.bind(this), mailProfile: this.mailProfile});
        const headers = {'Content-Type': 'application/json', Origin: origin};
        if (referrer) {
            headers.Referer = referrer;
        }
        const options = method === 'POST' ? {method, headers, body: raw ?? JSON.stringify({...this.payload, ...changes})} : {method};

        return handler.respond(new Request('https://' + host + '/api/contact', options));
    }
}

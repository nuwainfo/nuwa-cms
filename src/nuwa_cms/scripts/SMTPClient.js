/* SMTP submission over a per-request socket; authentication occurs only after TLS. */
class SMTPReplyError extends Error {
    constructor(code) {
        super('SMTP rejected the request');
        this.code = code;
    }
}


class SMTPDeliveryError extends Error {
    constructor(stage, cause) {
        super('SMTP delivery failed', {cause});
        this.diagnostic = 'SMTP_' + stage + (cause instanceof SMTPReplyError ? '_' + cause.code : '');
    }
}


class SMTPMessage {
    static base64(text) {
        const bytes = new TextEncoder().encode(text);
        return btoa(Array.from(bytes, byte => String.fromCharCode(byte)).join(''));
    }

    static header(text) {
        const words = [];
        let word = '';
        const encoder = new TextEncoder();

        for (const character of text) {
            if (encoder.encode(word + character).byteLength > 42) {
                words.push(word);
                word = '';
            }
            word += character;
        }
        if (word) {
            words.push(word);
        }

        return words.map(part => '=?UTF-8?B?' + SMTPMessage.base64(part) + '?=').join('\r\n ');
    }

    constructor(settings, inquiry) {
        this.settings = settings;
        this.inquiry = inquiry;
    }

    get source() {
        const {from, to} = this.settings;
        const encoded = SMTPMessage.base64(this.inquiry.body).match(/.{1,76}/g).join('\r\n');

        return [
            'From: <' + from + '>',
            'To: <' + to + '>',
            'Reply-To: <' + this.inquiry.email + '>',
            'Subject: ' + SMTPMessage.header(this.inquiry.subject),
            'Date: ' + new Date().toUTCString(),
            'Message-ID: <' + crypto.randomUUID() + '@' + from.split('@')[1] + '>',
            'MIME-Version: 1.0',
            'Content-Type: text/plain; charset=UTF-8',
            'Content-Transfer-Encoding: base64',
            '',
            encoded,
        ].join('\r\n');
    }
}


class SMTPConnection {
    constructor(socket) {
        this.socket = socket;
        socket.closed.catch(() => console.error('SMTP transport closed unexpectedly'));
        this.reader = socket.readable.getReader();
        this.writer = socket.writable.getWriter();
        this.decoder = new TextDecoder();
        this.buffer = '';
    }

    async _line() {
        while (!this.buffer.includes('\r\n')) {
            const {value, done} = await this.reader.read();
            if (done) {
                throw new Error('SMTP connection closed');
            }
            this.buffer += this.decoder.decode(value, {stream: true});
            if (this.buffer.length > 16384) {
                throw new Error('SMTP response too large');
            }
        }

        const end = this.buffer.indexOf('\r\n');
        const line = this.buffer.slice(0, end);
        this.buffer = this.buffer.slice(end + 2);
        return line;
    }

    async expect(codes) {
        const lines = [];
        let code = null;

        for (let count = 0; count < 100; count++) {
            const line = await this._line();
            const match = /^(\d{3})([ -])(.*)$/.exec(line);
            if (!match || (code !== null && code !== Number(match[1]))) {
                throw new Error('Invalid SMTP reply');
            }

            code = Number(match[1]);
            lines.push(match[3]);
            if (match[2] === ' ') {
                if (!codes.includes(code)) {
                    throw new SMTPReplyError(code);
                }

                return lines;
            }
        }

        throw new Error('SMTP reply too long');
    }

    async command(text, codes) {
        await this.writer.write(new TextEncoder().encode(text + '\r\n'));
        return this.expect(codes);
    }

    upgrade() {
        if (this.buffer) {
            throw new Error('Unexpected data before TLS');
        }

        this.reader.releaseLock();
        this.writer.releaseLock();
        return new SMTPConnection(this.socket.startTls());
    }
}


class SMTPClient {
    constructor(settings, connect) {
        this.settings = settings;
        this.connect = (address, options) => connect(address, options);
    }

    async _authenticate(connection, capabilities) {
        const mechanisms = capabilities.flatMap(line => {
            const match = /^AUTH[ =]+(.*)$/i.exec(line);
            return match ? match[1].toUpperCase().split(/\s+/) : [];
        });
        const {username, password} = this.settings;

        if (mechanisms.includes('PLAIN')) {
            const credentials = SMTPMessage.base64('\0' + username + '\0' + password);
            await connection.command('AUTH PLAIN ' + credentials, [235]);
            return;
        }

        if (!mechanisms.includes('LOGIN')) {
            throw new Error('SMTP lacks a supported authentication mechanism');
        }

        await connection.command('AUTH LOGIN', [334]);
        await connection.command(SMTPMessage.base64(username), [334]);
        await connection.command(SMTPMessage.base64(password), [235]);
    }

    async send(inquiry) {
        const {host, port, from, to} = this.settings;
        let socket;
        let connection;
        let stage = 'FORMAT';
        let timer;
        const timeout = new Promise((_unused, reject) => {
            timer = setTimeout(() => reject(new Error('SMTP timed out')), 15000);
        });

        const submit = async () => {
            const source = new SMTPMessage(this.settings, inquiry).source;
            stage = 'CONNECT';
            socket = this.connect({hostname: host, port}, {secureTransport: port === 465 ? 'on' : 'starttls'});
            connection = new SMTPConnection(socket);
            await socket.opened;

            stage = 'GREETING';
            await connection.expect([220]);
            const hello = 'EHLO ' + from.split('@')[1];
            stage = 'EHLO';
            let capabilities = await connection.command(hello, [250]);

            if (port === 587) {
                stage = 'STARTTLS';
                if (!capabilities.some(line => /^STARTTLS$/i.test(line))) {
                    throw new Error('SMTP requires TLS');
                }

                await connection.command('STARTTLS', [220]);
                stage = 'TLS';
                connection = connection.upgrade();
                socket = connection.socket;
                await socket.opened;

                stage = 'TLS_EHLO';
                capabilities = await connection.command(hello, [250]);
            }

            stage = 'AUTH';
            await this._authenticate(connection, capabilities);

            stage = 'SENDER';
            await connection.command('MAIL FROM:<' + from + '>', [250]);
            stage = 'RECIPIENT';
            await connection.command('RCPT TO:<' + to + '>', [250, 251]);

            stage = 'DATA';
            await connection.command('DATA', [354]);
            await connection.command(source + '\r\n.', [250]);
        };

        try {
            await Promise.race([submit(), timeout]);
        } catch (error) {
            throw new SMTPDeliveryError(stage, error);
        } finally {
            clearTimeout(timer);
            // Once DATA has been acknowledged the message is accepted; closing must not turn it into a retry.
            if (socket) {
                socket.close().catch(() => console.error('SMTP socket could not close'));
            }
        }
    }
}

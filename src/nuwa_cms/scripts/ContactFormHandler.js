/* A site's contact resource accepts an inquiry, never a user-chosen recipient. */
class ContactFormSettings {
    static validEmail(email) {
        return typeof email === 'string' && email.length <= contactFields.email.maxLength && !/[\r\n]/.test(email) &&
            /^[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?$/.test(email);
    }

    constructor(env) {
        this.siteKey = env.CONTACT_TURNSTILE_SITE_KEY;
        this.secret = env.CONTACT_TURNSTILE_SECRET;
        this.diagnostics = env.CONTACT_DIAGNOSTICS === '1';
        this.hostnames = new Set((env.CONTACT_HOSTNAMES || '').split(',').map(host => host.trim()).filter(Boolean));
        this.smtp = {
            host: env.CONTACT_SMTP_HOST,
            port: Number(env.CONTACT_SMTP_PORT || 587),
            username: env.CONTACT_SMTP_USERNAME,
            password: env.CONTACT_SMTP_PASSWORD,
            from: env.CONTACT_SMTP_FROM,
            to: env.CONTACT_SMTP_TO,
        };
    }

    enabled(hostname) {
        const {host, port, username, password, from, to} = this.smtp;
        return Boolean(this.siteKey && this.secret && this.hostnames.has(hostname) &&
            typeof host === 'string' && /^[A-Za-z0-9.-]+$/.test(host) &&
            [465, 587].includes(port) && username && password && !/[\0]/.test(username + password) &&
            ContactFormSettings.validEmail(from) && ContactFormSettings.validEmail(to));
    }
}


class ContactFormHandler {
    static ACTION = 'contact';
    static MAX_BYTES = 32768;

    constructor(env, connect, {verifyFetch = globalThis.fetch.bind(globalThis), mailProfile = {}} = {}) {
        this.settings = new ContactFormSettings(env);
        this.connect = connect;
        this.verifyFetch = verifyFetch;
        this.mailProfile = mailProfile;
    }

    static response(status, data = {}, headers = {}) {
        return Response.json(data, {status, headers: {'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex, nofollow', ...headers}});
    }

    _failure(status, diagnostic) {
        return ContactFormHandler.response(status, this.settings.diagnostics ? {diagnostic} : {});
    }

    async _readPayload(request) {
        const reader = request.body.getReader();
        const decoder = new TextDecoder();
        let size = 0;
        let body = '';

        try {
            while (true) {
                const {done, value} = await reader.read();
                if (done) {
                    return JSON.parse(body + decoder.decode());
                }

                size += value.byteLength;
                if (size > ContactFormHandler.MAX_BYTES) {
                    await reader.cancel();
                    return null;
                }
                body += decoder.decode(value, {stream: true});
            }
        } finally {
            reader.releaseLock();
        }
    }

    _fields(payload) {
        if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
            return null;
        }

        const fields = {};
        for (const [name, rule] of Object.entries(contactFields)) {
            const value = payload[name] ?? '';
            if (typeof value !== 'string' || value.length > rule.maxLength) {
                return null;
            }

            const trimmed = value.trim();
            if ((rule.required && !trimmed) || (name !== 'message' && /[\r\n\0]/.test(value))) {
                return null;
            }
            fields[name] = trimmed;
        }

        return ContactFormSettings.validEmail(fields.email) ? fields : null;
    }

    async _verify(token, hostname, ip) {
        if (typeof token !== 'string' || !token || token.length > 2048) {
            return false;
        }

        const body = new URLSearchParams({secret: this.settings.secret, response: token});
        if (ip) {
            body.set('remoteip', ip);
        }

        const response = await this.verifyFetch('https://challenges.cloudflare.com/turnstile/v0/siteverify', {
            method: 'POST',
            headers: {'Content-Type': 'application/x-www-form-urlencoded'},
            body,
            signal: AbortSignal.timeout(8000),
        });
        if (!response.ok) {
            return false;
        }

        const result = await response.json();
        return result.success === true && result.action === ContactFormHandler.ACTION && result.hostname === hostname;
    }

    async respond(request) {
        const receivedAt = new Date();
        const url = new URL(request.url);
        if (!['GET', 'POST'].includes(request.method)) {
            return ContactFormHandler.response(405, {}, {Allow: 'GET, POST'});
        }

        if (!this.settings.enabled(url.hostname)) {
            return this._failure(503, 'CONTACT_UNAVAILABLE');
        }

        if (request.method === 'GET') {
            return ContactFormHandler.response(200, {siteKey: this.settings.siteKey, action: ContactFormHandler.ACTION});
        }

        if (request.headers.get('Origin') !== url.origin) {
            return this._failure(403, 'CONTACT_ORIGIN');
        }

        if (!request.body || request.headers.get('Content-Type')?.split(';')[0].trim() !== 'application/json') {
            return this._failure(415, 'CONTACT_CONTENT_TYPE');
        }

        let payload;
        try {
            payload = await this._readPayload(request);
        } catch (error) {
            if (!(error instanceof SyntaxError)) {
                console.error('Contact request could not be read');
            }
            return this._failure(400, 'CONTACT_INPUT');
        }

        const fields = this._fields(payload);
        if (!fields) {
            return this._failure(400, 'CONTACT_INPUT');
        }

        try {
            if (!await this._verify(payload.token, url.hostname, request.headers.get('CF-Connecting-IP'))) {
                return this._failure(403, 'CONTACT_CHALLENGE');
            }
        } catch (_error) {
            console.error('Contact verification unavailable');
            return this._failure(503, 'CONTACT_VERIFICATION');
        }

        try {
            const inquiry = new ContactInquiry({...fields, sourcePath: payload.sourcePath}, request, receivedAt, this.mailProfile);
            await new SMTPClient(this.settings.smtp, this.connect).send(inquiry);
        } catch (error) {
            const diagnostic = error instanceof SMTPDeliveryError ? error.diagnostic : 'SMTP_UNKNOWN';
            console.error('Contact delivery failed: ' + diagnostic);
            return this._failure(502, diagnostic);
        }

        return ContactFormHandler.response(200, {accepted: true});
    }
}

/* Format a replyable inquiry while keeping website copy separate from transport. */
class ContactInquiry {
    static LABELS = {
        subject: 'Website contact inquiry',
        website: 'Website',
        page: 'Submitted from',
        submittedAt: 'Submitted at',
        contact: 'Contact details',
        name: 'Name',
        email: 'Email',
        company: 'Company',
        phone: 'Phone',
        message: 'Inquiry',
        empty: '—',
        reply: 'Reply to this email to contact the visitor.',
    };

    constructor(fields, request, receivedAt, profile = {}) {
        this.fields = fields;
        this.receivedAt = receivedAt;
        this.origin = new URL(request.url).origin;
        this.siteName = profile.siteName || new URL(this.origin).hostname;
        this.environment = profile.environment || '';
        this.timeZone = profile.timeZone || 'UTC';
        this.labels = {...ContactInquiry.LABELS, ...profile.labels};
        this.page = this._sourcePage(request.headers.get('Referer'), fields.sourcePath);
    }

    _sourcePage(referrer, sourcePath) {
        for (const candidate of [referrer, sourcePath]) {
            if (typeof candidate !== 'string' || !candidate || candidate.length > 2048 ||
                /[\x00-\x1F\x7F]/.test(candidate)) {
                continue;
            }

            try {
                const page = new URL(candidate, this.origin);
                if (page.origin === this.origin && !page.username && !page.password) {
                    return this.origin + page.pathname;
                }
            } catch (_error) {
                // Optional attribution may be absent or malformed; the verified request origin remains authoritative.
            }
        }

        return this.origin + '/';
    }

    get email() {
        return this.fields.email;
    }

    get siteLabel() {
        return this.environment ? this.siteName + ' · ' + this.environment : this.siteName;
    }

    get subject() {
        return '[' + this.siteLabel + '] ' + this.labels.subject;
    }

    get submittedTime() {
        const formatter = new Intl.DateTimeFormat('en-CA', {
            timeZone: this.timeZone,
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
            hourCycle: 'h23',
            timeZoneName: 'shortOffset',
        });
        const parts = Object.fromEntries(formatter.formatToParts(this.receivedAt).map(part => [part.type, part.value]));

        return parts.year + '-' + parts.month + '-' + parts.day + ' ' +
            parts.hour + ':' + parts.minute + ':' + parts.second + ' (' + this.timeZone + ', ' + parts.timeZoneName + ')';
    }

    get body() {
        const {labels, fields, siteLabel, page, submittedTime} = this;
        return [
            this.subject,
            '────────────────────',
            labels.website + ': ' + siteLabel + ' (' + this.origin + ')',
            labels.page + ': ' + page,
            labels.submittedAt + ': ' + submittedTime,
            '',
            labels.contact,
            '────────────────────',
            labels.name + ': ' + fields.name,
            labels.email + ': ' + fields.email,
            labels.company + ': ' + (fields.company || labels.empty),
            labels.phone + ': ' + (fields.phone || labels.empty),
            '',
            labels.message,
            '────────────────────',
            fields.message,
            '',
            labels.reply,
        ].join('\r\n').replace(/\r?\n/g, '\r\n');
    }
}

/** Picks a reader's language: the one they chose before, otherwise the first of their languages that the site has. */
class LanguagePreference {
    static TRADITIONAL_CHINESE = 'zh-hant';
    static SIMPLIFIED_CHINESE = 'zh-hans';
    static SIMPLIFIED_CHINESE_TAG = /^zh-(?:hans|cn|sg|my)(?:-|$)/;

    // Readers whose languages the site lacks are more likely to know English than the site's own language.
    static INTERNATIONAL = 'en';

    static _identify(tag) {
        const normalized = tag.toLowerCase().replaceAll('_', '-');
        if (this.SIMPLIFIED_CHINESE_TAG.test(normalized)) {
            return this.SIMPLIFIED_CHINESE;
        }

        const [language] = normalized.split('-');

        return language === 'zh' ? this.TRADITIONAL_CHINESE : language;
    }

    static _parseEntry(entry) {
        const [tag, ...parameters] = entry.split(';').map((part) => part.trim());
        const quality = parameters.find((parameter) => /^q\s*=/i.test(parameter));

        return {tag, weight: quality === undefined ? 1 : Number(quality.split('=')[1])};
    }

    /** List the languages of an Accept-Language header, the preferred one first. */
    static parseHeader(header) {
        return header.split(',').map((entry) => this._parseEntry(entry))
            .filter(({tag, weight}) => tag !== '' && tag !== '*' && weight > 0 && weight <= 1)
            .sort((left, right) => right.weight - left.weight)
            .map(({tag}) => tag);
    }

    static readCookie(header, name) {
        const entries = header.split(';').map((entry) => entry.trim());
        const saved = entries.find((entry) => entry.startsWith(`${name}=`));

        return saved === undefined ? null : saved.slice(name.length + 1).trim();
    }

    constructor({locales, defaultLocale}) {
        this.keys = new Set(locales.map((locale) => locale.key));
        this.keysByLanguage = new Map(locales.map((locale) => [locale.language.toLowerCase(), locale.key]));
        this.defaultLocale = defaultLocale;
    }

    /** Return the locale key for a saved choice, which may be null, and the browser's languages in order. */
    choose(saved, languages) {
        if (this.keys.has(saved)) {
            return saved;
        }

        for (const tag of languages) {
            const key = this.keysByLanguage.get(LanguagePreference._identify(tag));
            if (key !== undefined) {
                return key;
            }
        }

        const international = this.keysByLanguage.get(LanguagePreference.INTERNATIONAL);

        return languages.length === 0 || international === undefined ? this.defaultLocale : international;
    }

    chooseFromHeaders(headers, cookieName) {
        const saved = LanguagePreference.readCookie(headers.get('Cookie') ?? '', cookieName);

        return this.choose(saved, LanguagePreference.parseHeader(headers.get('Accept-Language') ?? ''));
    }
}

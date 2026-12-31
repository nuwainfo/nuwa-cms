import assert from 'node:assert/strict';
import {test} from 'node:test';
import vm from 'node:vm';

class BrowserFixture {
    constructor() {
        this.window = {};
        this.submit = {disabled: true};
        this.status = {textContent: ''};
        this.challenge = {clientWidth: 330};
        this.controls = {
            'button[type="submit"]': this.submit,
            '[role="status"]': this.status,
            '[data-contact-challenge]': this.challenge,
        };
        this.form = {
            action: '/api/contact',
            dataset: {loading: 'loading', unavailable: 'unavailable', challengeLanguage: 'en'},
            querySelector: selector => this.controls[selector],
            addEventListener: () => {},
            closest: () => ({addEventListener: (_event, callback) => this.open = callback}),
        };
        this.document = {
            querySelectorAll: () => [this.form],
            createElement: () => ({remove() {}}),
            head: {append: script => this.loadProvider(script)},
        };
    }

    loadProvider(script) {
        queueMicrotask(() => {
            if (this.failLoad) {
                script.onerror();
                return;
            }

            this.window.turnstile = {
                ready() {
                    // The real provider rejects ready() when loaded asynchronously.
                    if (script.async) {
                        throw new Error('Remove async/defer before using turnstile.ready()');
                    }
                },
                render: (_container, options) => {
                    this.rendered = true;
                    options.callback('fixture-token');
                    return 'widget';
                },
            };
            try {
                const callback = new URL(script.src).searchParams.get('onload');
                if (callback) {
                    this.window[callback]();
                }
                script.onload?.();
            } catch (error) {
                this.error = error;
            }
        });
    }

    async visit() {
        vm.runInNewContext(clientSource, {window: this.window, document: this.document, setTimeout, clearTimeout,
            fetch: async () => ({ok: true, json: async () => ({siteKey: 'fixture-key', action: 'contact'})})});
        this.open({currentTarget: {open: true}});
        await new Promise(resolve => setImmediate(resolve));
    }
}


test('Opening a contact form lazily loads the async Turnstile script and enables valid submissions', async () => {
    const browser = new BrowserFixture();
    await browser.visit();

    assert.equal(browser.error, undefined, 'The async provider must not be initialized using ready()');
    assert.equal(browser.rendered, true, 'The challenge should render after the provider load callback');
    assert.equal(browser.submit.disabled, false);
    assert.equal(browser.status.textContent, '');
});

test('A provider load failure keeps the form disabled and allows reopening to retry', async () => {
    const browser = new BrowserFixture();
    browser.failLoad = true;
    await browser.visit();

    assert.equal(browser.submit.disabled, true);
    assert.equal(browser.status.textContent, 'unavailable');

    browser.failLoad = false;
    browser.open({currentTarget: {open: true}});
    await new Promise(resolve => setImmediate(resolve));

    assert.equal(browser.rendered, true);
    assert.equal(browser.submit.disabled, false);
});

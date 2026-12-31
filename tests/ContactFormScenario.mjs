import assert from 'node:assert/strict';
import {test} from 'node:test';

test('Reader submits an inquiry through STARTTLS and staff receives a replyable UTF-8 message', async () => {
    const scenario = new ContactScenario();
    const settings = await scenario.request('GET');
    assert.equal(settings.status, 200);
    assert.deepEqual(await settings.json(), {siteKey: 'fixture-sitekey', action: 'contact'});

    const response = await scenario.request('POST', {to: 'attacker@example.net'});
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), {accepted: true});
    assert.equal(response.headers.get('Cache-Control'), 'no-store');
    assert.equal(scenario.smtp.messages.length, 1);

    const message = scenario.smtp.messages[0];
    assert.match(message, /^From: <sender@example.com>\r\nTo: <contact@example.com>\r\nReply-To: <reader@example.net>/);
    const encoded = message.split('\r\n\r\n')[1].replace(/\r\n\.\r\n$/, '').replace(/\r\n/g, '');
    assert.match(Buffer.from(encoded, 'base64').toString('utf8'), /王小明[\s\S]*請問如何導入 AI/);
    assert.match(Buffer.from(encoded, 'base64').toString('utf8'), /\.Bcc: attacker@example.net/);

    const replay = await scenario.request();
    assert.equal(replay.status, 403);
    assert.equal(scenario.smtp.messages.length, 1, 'A replay must not send a second message');
});


test('Another site can use implicit TLS and PLAIN without changing the contact handler', async () => {
    const scenario = new ContactScenario({port: 465, mechanism: 'PLAIN'});
    scenario.env.CONTACT_SMTP_TO = 'other@example.com';

    assert.equal((await scenario.request()).status, 200);
    assert.match(scenario.smtp.messages[0], /To: <other@example.com>/);
    assert.ok(scenario.smtp.commands.every(item => item.secure));
});


test('Malformed fields, header injection, cross-origin requests and oversized bodies never connect to SMTP', async () => {
    const scenario = new ContactScenario();
    for (const data of [{name: ''}, {email: 'reader@example.net\r\nBcc: attacker@example.net'}, {message: 'x'.repeat(4001)}, {message: 1}]) {
        assert.equal((await scenario.request('POST', data)).status, 400);
    }

    assert.equal((await scenario.request('POST', {}, {raw: 'x'.repeat(40000)})).status, 400);
    assert.equal((await scenario.request('POST', {}, {origin: 'https://attacker.example.net'})).status, 403);
    assert.equal(scenario.verified.size, 0);
    assert.equal(scenario.smtp.sockets, 0);
});


test('Missing, invalid, wrong-site and wrong-action challenges do not send mail', async () => {
    const scenario = new ContactScenario();
    for (const token of ['', 'invalid', 'wrong-host', 'wrong-action']) {
        assert.equal((await scenario.request('POST', {token})).status, 403);
    }

    assert.equal(scenario.smtp.sockets, 0);
    assert.equal((await scenario.request('GET', {}, {host: 'preview.example.com'})).status, 503);
    delete scenario.env.CONTACT_SMTP_PASSWORD;
    assert.equal((await scenario.request('GET')).status, 503);
    assert.equal((await scenario.request()).status, 503);
});


test('Failed TLS and rejected mail produce a retryable delivery error, not success', async () => {
    const insecure = new ContactScenario({startTLS: false});
    insecure.env.CONTACT_DIAGNOSTICS = '1';
    const failedTLS = await insecure.request();
    assert.equal(failedTLS.status, 502);
    assert.deepEqual(await failedTLS.json(), {diagnostic: 'SMTP_STARTTLS'});
    assert.equal(insecure.smtp.commands.length, 1);
    assert.equal(insecure.smtp.messages.length, 0);

    const rejected = new ContactScenario({reject: true});
    rejected.env.CONTACT_DIAGNOSTICS = '1';
    const failedDelivery = await rejected.request();
    assert.equal(failedDelivery.status, 502);
    assert.deepEqual(await failedDelivery.json(), {diagnostic: 'SMTP_DATA_550'});
    assert.equal(rejected.smtp.messages.length, 0);
});

test('SMTP failure diagnostics expose only a safe stage in diagnostic environments', async () => {
    const scenario = new ContactScenario({reject: true});
    const publicResponse = await scenario.request();

    assert.equal(publicResponse.status, 502);
    assert.deepEqual(await publicResponse.json(), {});
});

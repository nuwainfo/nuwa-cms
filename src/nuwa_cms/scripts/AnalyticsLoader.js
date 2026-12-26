/* Counts visits on the official site only, and leaves out readers who ask not to be tracked. */
(() => {
    const config = document.currentScript.dataset;
    const isOptedOut = navigator.doNotTrack === '1' || navigator.globalPrivacyControl === true;
    if (location.hostname !== config.domain || isOptedOut) {
        return;
    }

    for (const source of config.scripts.split(' ')) {
        const script = document.createElement('script');
        script.src = new URL(source, config.endpoint).href;
        script.async = false;
        script.dataset.websiteId = config.websiteId;
        script.dataset.domains = config.domain;
        script.dataset.doNotTrack = 'true';

        if (config.excludesQuery === 'true') {
            script.dataset.excludeSearch = 'true';
            script.dataset.excludeHash = 'true';
        }

        document.head.append(script);
    }
})();

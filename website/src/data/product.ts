/**
 * Zentrale, im App-Repository (TimInTech/blitztext-linux) verifizierte
 * Produktmetadaten. Einzige Stelle, an der Version und URLs gepflegt werden.
 *
 * Stabile Release-Version und App-Version im Repository: v0.9.3.
 */
export const product = {
  name: 'Blitztext Linux',
  version: '0.9.3',
  license: 'MIT',
  os: 'Linux',
  // Origin der GitHub-Pages-Auslieferung. Der Unterpfad (`base`) wird zentral
  // über `withBase` bzw. `import.meta.env.BASE_URL` ergänzt.
  siteUrl: 'https://timintech.github.io',
  originalUrl: 'https://github.com/cmagnussen/blitztext-app',
  imprintUrl: 'https://www.blackboat.com/impressum',
  privacyUrl: 'https://www.blackboat.com/datenschutz',
  repoUrl: 'https://github.com/TimInTech/blitztext-linux',
  releasesUrl: 'https://github.com/TimInTech/blitztext-linux/releases',
  latestReleaseUrl: 'https://github.com/TimInTech/blitztext-linux/releases/tag/v0.9.3',
  setupDocUrl: 'https://github.com/TimInTech/blitztext-linux/blob/main/docs/setup.md',
  licenseUrl: 'https://github.com/TimInTech/blitztext-linux/blob/main/LICENSE',
  // Installationsbefehle: wörtlich aus dem README des App-Repositorys übernommen.
  install: {
    quick: 'sudo apt install git\ngit clone https://github.com/TimInTech/blitztext-linux.git\ncd blitztext-linux\nbash scripts/install.sh',
    verify: 'bash scripts/verify.sh',
    run: './run.sh',
    autostart: 'systemctl --user start blitztext-linux',
  },
} as const;

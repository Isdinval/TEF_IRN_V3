'use client';

import posthog from 'posthog-js';

const projectToken = process.env.NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN;
const host = process.env.NEXT_PUBLIC_POSTHOG_HOST;

let initialized = false;

export function initializePostHog() {
  if (initialized || posthog.__loaded) return;

  if (!projectToken || !host) {
    if (process.env.NODE_ENV !== 'production') {
      throw new Error(
        !projectToken
          ? 'NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN variable required by PostHog is missing or un-configured, this causes events to be silently missed. This error stops appearing once NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN is configured'
          : 'NEXT_PUBLIC_POSTHOG_HOST variable required by PostHog is missing or un-configured, this causes events to be silently missed. This error stops appearing once NEXT_PUBLIC_POSTHOG_HOST is configured'
      );
    }
    return;
  }

  posthog.init(projectToken, {
    api_host: host,
    person_profiles: 'identified_only',
    // App Router : les navigations côté client (Link, router.push) ne
    // rechargent pas la page. Sans cette option, seul le premier chargement
    // produit un $pageview et les funnels basés sur les pages (landing →
    // inscription, page tarifs) sont sous-comptés.
    capture_pageview: 'history_change',
    capture_exceptions: true,
    // Origine YouTube : ?v=<code> sur le lien de la chaîne ou d'une vidéo.
    // Stocké une seule fois et joint à tous les événements suivants (dont signup_success).
    loaded: (ph) => {
      const v = new URLSearchParams(window.location.search).get('v');
      if (v) ph.register_once({ yt_video: v.slice(0, 80) });
    },
  });
  initialized = true;
}

export function PostHogProvider({ children }: { children: React.ReactNode }) {
  initializePostHog();

  return children;
}

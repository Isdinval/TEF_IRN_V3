import React from "react";
import { Scale } from "lucide-react";
import { LegalPageShell } from "@/components/legal/LegalPageShell";

export default function MentionsLegalesPage() {
  return (
    <LegalPageShell
      icon={Scale}
      badge="Informations légales"
      title="Mentions légales"
      lastUpdated="17 décembre 2026"
    >
      <div>
        <h2>1. Éditeur du site</h2>
        <p>
          Le site LlamaKusi est édité par :<br />
          <strong>Olivier RAYMOND</strong>, entrepreneur individuel (micro-entrepreneur)
          <br />
          Siège : 6 avenue du Jas, 13180 Gignac-la-Nerthe, France
          <br />
          SIREN : 918 705 492 &middot; SIRET : 918 705 492 00026
          <br />
          TVA non applicable, art. 293 B du CGI
          <br />
          Directeur de la publication : Olivier RAYMOND
          <br />
          Contact : <a href="mailto:contact@llamakusi.com">contact@llamakusi.com</a>
        </p>
      </div>

      <div>
        <h2>2. Hébergement</h2>
        <p>
          Le site LlamaKusi est hébergé par :<br />
          <strong>Vercel Inc.</strong>
          <br />
          440 N Barranca Ave #4133, Covina, CA 91723, États-Unis
          <br />
          <a href="https://vercel.com" target="_blank" rel="noopener noreferrer">
            vercel.com
          </a>
        </p>
        <p>
          La base de données et l'authentification sont opérées par :<br />
          <strong>Supabase Pte Ltd</strong>
          <br />
          970 Toa Payoh North #07-04, Singapour 318992
          <br />
          <a href="https://supabase.com" target="_blank" rel="noopener noreferrer">
            supabase.com
          </a>
        </p>
      </div>

      <div>
        <h2>3. Propriété intellectuelle</h2>
        <p>
          L'ensemble du contenu présent sur le site LlamaKusi (guides, leçons,
          exercices, textes, illustrations, logo, charte graphique, code source) est
          protégé par le droit d'auteur et le droit des marques. Toute reproduction ou
          représentation, totale ou partielle, sans autorisation écrite préalable, est
          interdite et constitue une contrefaçon sanctionnée par les articles L.335-2 et
          suivants du Code de la propriété intellectuelle.
        </p>
      </div>

      <div>
        <h2>4. Données personnelles</h2>
        <p>
          Le traitement des données personnelles collectées sur LlamaKusi est détaillé
          dans notre{" "}
          <a href="/tef-irn/politique-de-confidentialite">
            Politique de confidentialité
          </a>
          .
        </p>
      </div>

      <div>
        <h2>5. Droit applicable</h2>
        <p>
          Les présentes mentions légales sont régies par le droit français. Tout litige
          relève, à défaut de résolution amiable, de la compétence des tribunaux
          français.
        </p>
      </div>
    </LegalPageShell>
  );
}

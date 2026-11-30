import type { Metadata } from 'next';
import { createClient } from '@/lib/supabase-server';
import GuidesList from './GuidesList';
import { Guide } from '@/types/guides';
import JsonLd from '@/components/shared/JsonLd';
import { siteUrl } from '@/lib/site';

export const metadata: Metadata = {
  alternates: { canonical: `${siteUrl}/tef-irn/guides` },
};

export default async function GuidesPage() {
  const supabase = await createClient();
  const { data, error } = await supabase
    .from('guides')
    .select('id, slug, title, parcours_id, level, category, type, product, silo_role, description, reading_time, image_url, image_caption, icon, is_published, created_at, updated_at')
    .eq('is_published', true)
    .order('created_at', { ascending: false });

  if (error) {
    console.error('Error fetching guides:', error);
  }

  // Les guides examen civique ont leur propre catalogue (/examen-civique/guides) —
  // ne pas les dupliquer ici, avec des liens et CTA pensés pour le TEF IRN.
  const guides: Guide[] = (data || [])
    .filter((g) => g.product !== 'examen-civique')
    .map((g) => ({ ...g, content: null }));
  const guidesUrl = `${siteUrl}/tef-irn/guides`;

  const collectionSchema = {
    "@context": "https://schema.org",
    "@type": "CollectionPage",
    "name": "Guides et Ressources TEF IRN - LlamaKusi",
    "description": "Retrouvez tous nos guides gratuits pour réussir votre examen TEF IRN : méthodologie, exercices, vocabulaire et grammaire.",
    "url": guidesUrl,
    "mainEntity": {
      "@type": "ItemList",
      "itemListElement": guides.map((guide, index) => ({
        "@type": "ListItem",
        "position": index + 1,
        "url": `${guidesUrl}/${guide.slug}`,
        "name": guide.title
      }))
    }
  };

  // Optionnel : BreadcrumbList pour la liste
  const breadcrumbSchema = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    "itemListElement": [
      {
        "@type": "ListItem",
        "position": 1,
        "name": "Accueil",
        "item": siteUrl
      },
      {
        "@type": "ListItem",
        "position": 2,
        "name": "Guides TEF IRN",
        "item": guidesUrl
      }
    ]
  };

  return (
    <>
      <JsonLd data={collectionSchema} id="guides-collection-schema" />
      <JsonLd data={breadcrumbSchema} id="guides-breadcrumb" />
      <GuidesList initialGuides={guides} />
    </>
  );
}

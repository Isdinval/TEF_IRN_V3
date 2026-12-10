import { Metadata } from 'next';
import { createClient } from '@/lib/supabase-server';
import { siteUrl } from '@/lib/site';
import { getLessonBySlug, getLessonById } from '@/lib/parcours';

export async function generateMetadata(props: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await props.params;
  const supabase = await createClient();

  let lesson = await getLessonBySlug(slug, supabase);

  // Backward compatibility check for metadata
  const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
  if (!lesson && uuidRegex.test(slug)) {
    lesson = await getLessonById(slug, supabase);
  }

  if (!lesson) {
    return { title: 'Leçon non trouvée', alternates: { canonical: `/tef-irn/lessons/${slug}` } };
  }

  // Les titres de leçon sont de la forme « Titre court | sous-titre long » : seul le titre court va dans <title> (Bing signale > 70 car.).
  const title = `${lesson.title.split(' | ')[0]} (${lesson.level})`;
  const description = lesson.objective || `Apprenez ${lesson.title} pour réussir votre examen TEF IRN. Leçon interactive niveau ${lesson.level}.`;

  return {
    title,
    description: description.slice(0, 160),
    keywords: [
      `Leçon ${lesson.title}`,
      `TEF IRN ${lesson.category}`,
      `Français niveau ${lesson.level}`,
      "Préparation TEF IRN",
      "Examen de français nationalité",
      "LlamaKusi leçons",
      lesson.category
    ],
    alternates: {
      canonical: `/tef-irn/lessons/${lesson.slug}`,
    },
    openGraph: {
      title: `${title} - Leçon TEF IRN | LlamaKusi`,
      description,
      type: 'article',
      url: `${siteUrl}/tef-irn/lessons/${lesson.slug}`,
      siteName: 'LlamaKusi',
    },
    twitter: {
      card: 'summary_large_image',
      title: `${title} - Leçon TEF IRN | LlamaKusi`,
      description,
    },
  };
}

export default function LessonLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}

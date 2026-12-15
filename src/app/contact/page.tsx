import type { Metadata } from "next";
import { Mail } from "lucide-react";
import { Header } from "@/components/landing/Header";
import { Footer } from "@/components/landing/Footer";
import { PageHeader } from "@/components/shared/PageHeader";
import { contactEmail, socialLinks, siteUrl } from "@/lib/site";

export const metadata: Metadata = {
  title: "Contact - LlamaKusi",
  description:
    "Une question sur LlamaKusi, le TEF IRN ou l'Examen Civique ? Écrivez-nous par email ou retrouvez-nous sur nos réseaux sociaux.",
  alternates: { canonical: `${siteUrl}/contact` },
};

export default function ContactPage() {
  return (
    <div className="flex flex-col min-h-screen bg-white">
      <Header />
      <main className="flex-1 pt-20">
        <div className="max-w-3xl mx-auto px-6 py-16 flex flex-col gap-8">
          <PageHeader
            badge="Contact"
            title="Une question ?"
            highlight="Écrivez-nous"
            description="Une question sur la préparation au TEF IRN ou à l'Examen Civique, un problème avec votre compte ? Nous vous répondons par email."
          />

          <a
            href={`mailto:${contactEmail}`}
            className="flex items-center gap-4 rounded-2xl border border-zinc-200 bg-zinc-50 p-6 font-bold text-zinc-900 hover:border-indigo-600"
          >
            <Mail className="h-6 w-6 text-indigo-600" />
            {contactEmail}
          </a>

          <section>
            <h2 className="mb-4 text-lg font-black text-zinc-900">Retrouvez-nous aussi sur</h2>
            <ul className="flex flex-wrap gap-3">
              {socialLinks.map((link) => (
                <li key={link.id}>
                  <a
                    href={link.href}
                    target="_blank"
                    rel="noopener noreferrer me"
                    className="inline-block rounded-full border border-zinc-200 px-5 py-2 text-sm font-bold text-zinc-700 hover:border-indigo-600 hover:text-indigo-600"
                  >
                    {link.name}
                  </a>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </main>
      <Footer />
    </div>
  );
}

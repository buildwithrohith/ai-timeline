import { Lifeline } from "@/components/lifeline/lifeline"
import {
  LifelineFooter,
  LifelineNav,
  LifelineShell,
  LifelineStage,
} from "@/components/lifeline-shell"
import { ThemeSwitcher } from "@/components/theme-switcher"
import { aiTimeline } from "@/lib/ai-timeline"

/**
 * The nav is load-bearing, not decoration: the rail measures its start from
 * `data-site-nav-logo` and its end from `data-site-nav-inner`, both set inside
 * LifelineShell. Remove the nav and the rail runs edge to edge instead.
 */
export default function Page() {
  const eventCount = aiTimeline.markers.reduce((n, m) => n + m.events.length, 0)
  const linkClass =
    "underline decoration-zinc-400 underline-offset-2 transition-colors hover:text-black dark:decoration-zinc-700 dark:hover:text-white"

  return (
    <LifelineShell>
      <LifelineNav
        logo={
          <span className="text-sm font-medium tracking-tight">
            A short history of AI
          </span>
        }
        logoHref="/"
        logoLabel="A short history of AI"
      >
        <ThemeSwitcher />
      </LifelineNav>

      <LifelineStage>
        <Lifeline
          markers={aiTimeline.markers}
          birthYear={aiTimeline.birthYear}
          title={aiTimeline.name}
          mode="page"
          className="h-full"
        />
      </LifelineStage>

      <LifelineFooter>
        <p className="text-[13px] leading-relaxed text-zinc-500">
          {eventCount} events, {aiTimeline.birthYear} to {aiTimeline.endYear}.
          Every line links to a primary source. Model, compute and cluster data
          from{" "}
          <a
            href="https://epoch.ai/data"
            target="_blank"
            rel="noopener noreferrer"
            className={linkClass}
          >
            Epoch AI
          </a>
          , used under{" "}
          <a
            href="https://creativecommons.org/licenses/by/4.0/"
            target="_blank"
            rel="noopener noreferrer"
            className={linkClass}
          >
            CC BY 4.0
          </a>
          .
        </p>
      </LifelineFooter>
    </LifelineShell>
  )
}

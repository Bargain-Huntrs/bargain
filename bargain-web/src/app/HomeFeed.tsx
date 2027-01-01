"use client";

/* The future of shopping — the homepage IS the store.
 * TikTok proved content-first beats chrome-first; we apply it to commerce.
 * Owner directive 2026-12-31: the feed stays center stage, but desktop gets
 * monetization chrome — left nav/stores rail, right affiliate-deals/ads rail.
 * Mobile keeps the pure full-bleed feed. The fox lockup is the brand again. */

import { useEffect, useState, useCallback, useRef } from "react";
import DropCountdown from "@/components/marketplace/DropCountdown";
import Link from "next/link";
import {
  browseMarketplace, getPublicDeals, marketplacePhotoUrl,
  listFeedComments, postFeedComment, getFeedLikes, toggleFeedLike, batchFeedLikes, batchFeedComments,
  type MarketplaceItem, type ArbitrageDeal, type FeedComment,
} from "@/lib/api";

type FeedEntry =
  | { kind: "manifesto" }
  | { kind: "item"; item: MarketplaceItem }
  | { kind: "deal"; deal: ArbitrageDeal }
  | { kind: "explore" };

/* retailer feeds hand us breadcrumb paths — "home>furniture>kitchen & dining
 * furniture>dining chairs>shop by material>upholstered dining chairs". the leaf
 * is the category; the path is noise, and nav artifacts ("shop by X", "all Y")
 * are never the category. owner directive 2027-01-01: chips read like words,
 * not breadcrumbs. */
function cleanCategory(raw: string): string {
  const segs = (raw || "").split(/[>/|]/).map((s) => s.trim().toLowerCase()).filter(Boolean)
    .filter((s) => !/^shop\s+(by|all|for)\b/.test(s) && s !== "all");
  if (!segs.length) return "";
  return segs[segs.length - 1].replace(/^all\s+/, "");
}

function discountPercent(deal: ArbitrageDeal): number {
  if (!deal.historical_avg || deal.historical_avg <= deal.buy_price) return 0;
  return Math.round(((deal.historical_avg - deal.buy_price) / deal.historical_avg) * 100);
}

function bigImageUrl(url: string): string {
  // amazon image urls are parameterizable — upgrade thumbnail modifiers
  // (_AC_SR240,220_ etc) to the large render; non-amazon urls pass through
  return url.replace(/\._AC_[A-Z0-9,]+_\./, "._AC_SL1500_.");
}

const FEED_ZOOM: Record<number, string> = {
  14: "animate-[feedscale_14s_ease-in-out_infinite_alternate]",
  16: "animate-[feedscale_16s_ease-in-out_infinite_alternate]",
};

function FeedMedia({ src, alt, zoomSecs }: { src: string; alt: string; zoomSecs: number }) {
  const [failed, setFailed] = useState(false);
  const imgRef = useRef<HTMLImageElement>(null);

  useEffect(() => {
    // dead-image detection, commit-safe: legacy amazon urls serve a 1x1
    // tracking gif that LOADS successfully — onerror never fires, and cached
    // images can complete before onload attaches. measure after mount.
    const img = imgRef.current;
    if (img && img.complete && img.naturalWidth > 0 && (img.naturalWidth < 50 || img.naturalHeight < 50)) {
      setFailed(true);
    }
  }, []);

  if (failed) return <div className="absolute inset-0 bg-gradient-to-br from-emerald-950 via-zinc-900 to-black" />;
  const big = bigImageUrl(src);
  return (
    <>
      {/* blurred self-fill — the letterbox trick: any image becomes cinematic */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={big} alt="" aria-hidden referrerPolicy="no-referrer"
        className="absolute inset-0 h-full w-full object-cover scale-110 blur-2xl opacity-40" />
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img ref={imgRef} src={big} alt={alt} referrerPolicy="no-referrer" onError={() => setFailed(true)}
        onLoad={(e) => {
          const img = e.currentTarget;
          if (img.naturalWidth < 50 || img.naturalHeight < 50) setFailed(true);
        }}
        className={`absolute inset-0 h-full w-full object-contain ${FEED_ZOOM[zoomSecs] ?? FEED_ZOOM[16]}`} />
    </>
  );
}

function shareOrCopy(title: string, url: string) {
  if (typeof navigator !== "undefined" && navigator.share) {
    navigator.share({ title, url }).catch(() => {});
  } else if (typeof navigator !== "undefined") {
    navigator.clipboard?.writeText(url).catch(() => {});
  }
}

/* comments bottom-sheet — TikTok grammar: the conversation lives ON the card,
 * never navigates away. public read, auth write. */
function CommentsSheet({ targetType, targetId, onClose, onPosted }: {
  targetType: "item" | "deal"; targetId: string; onClose: () => void; onPosted: () => void;
}) {
  const [comments, setComments] = useState<FeedComment[]>([]);
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    listFeedComments(targetType, targetId).then((res) => {
      setComments(res.comments || []);
      setLoaded(true);
    }).catch(() => setLoaded(true));
  }, [targetType, targetId]);

  async function post() {
    const token = typeof window !== "undefined" ? localStorage.getItem("bargain_auth_token") : null;
    if (!token) {
      window.location.href = "/login?next=/";
      return;
    }
    if (!body.trim() || busy) return;
    setBusy(true);
    try {
      await postFeedComment(token, targetType, targetId, body.trim());
      const res = await listFeedComments(targetType, targetId);
      setComments(res.comments || []);
      setBody("");
      onPosted();
    } catch { /* the input keeps the text — nothing lost */ }
    finally { setBusy(false); }
  }

  return (
    <div className="absolute inset-0 z-40 flex flex-col justify-end" onClick={onClose}>
      <div className="absolute inset-0 bg-black/60 backdrop-blur-[2px]" />
      <div className="relative flex max-h-[70%] flex-col rounded-t-3xl border-t border-zinc-700/60 bg-zinc-950"
        onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-zinc-800/80">
          <p className="text-sm font-bold text-white">{comments.length > 0 ? `${comments.length} comments` : "comments"}</p>
          <button onClick={onClose} className="text-zinc-400 hover:text-white text-lg leading-none px-1">✕</button>
        </div>
        <div className="flex-1 overflow-y-auto px-5 py-3 space-y-4 min-h-32">
          {!loaded && <div className="h-16 rounded-xl bg-zinc-900 animate-pulse" />}
          {loaded && comments.length === 0 && (
            <p className="py-6 text-center text-sm text-zinc-500">no comments yet — say the first thing</p>
          )}
          {comments.map((c) => (
            <div key={c.id}>
              <p className="text-xs font-bold text-emerald-400/90">{c.authorName}</p>
              <p className="mt-0.5 text-sm leading-relaxed text-zinc-200">{c.body}</p>
            </div>
          ))}
        </div>
        <div className="flex items-center gap-2 border-t border-zinc-800/80 px-4 py-3">
          <input value={body} onChange={(e) => setBody(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") post(); }}
            placeholder="add a comment…" maxLength={1000}
            className="flex-1 rounded-full bg-zinc-900 border border-zinc-700/60 px-4 py-2.5 text-sm focus:outline-none focus:border-emerald-500" />
          <button onClick={post} disabled={busy || !body.trim()}
            className="rounded-full bg-emerald-500 px-4 py-2.5 text-sm font-bold text-black disabled:opacity-40 hover:bg-emerald-400">
            post
          </button>
        </div>
      </div>
    </div>
  );
}

/* persisted hearts — the save button is a real vote, not a decoration.
 * unauthed taps funnel to login: the like is worth the account. */
function useLikes(targetType: "item" | "deal", targetId: string, initialCount?: number) {
  /* no per-card mount fetch — the parent batches counts for the whole feed
   * in two requests. per-card fetching was the traffic amplifier behind the
   * 2027-01-01 pool incident: ~100 concurrent requests per homepage load. */
  const [liked, setLiked] = useState(false);
  const [count, setCount] = useState<number | null>(initialCount ?? null);
  useEffect(() => {
    if (initialCount !== undefined) setCount(initialCount);
  }, [initialCount]);
  const toggle = useCallback(async () => {
    const token = typeof window !== "undefined" ? localStorage.getItem("bargain_auth_token") : null;
    if (!token) {
      window.location.href = "/login?next=/";
      return;
    }
    // optimistic — the heart answers instantly, the server catches up
    setLiked((prev) => !prev);
    setCount((prev) => (prev == null ? prev : Math.max(0, prev + (liked ? -1 : 1))));
    try {
      const res = await toggleFeedLike(token, targetType, targetId);
      setLiked(res.liked);
      setCount(res.count);
    } catch { /* revert silently — the next load shows truth */
      setLiked((prev) => !prev);
    }
  }, [targetType, targetId, liked]);
  return { liked, count, toggle };
}

/* hook the comment layer into a card — count + sheet state in one bundle */
function useComments(targetType: "item" | "deal", targetId: string, initialCount?: number) {
  /* batch-fed like useLikes — refresh() survives for post-comment updates */
  const [open, setOpen] = useState(false);
  const [count, setCount] = useState<number | null>(initialCount ?? null);
  const refresh = useCallback(() => {
    listFeedComments(targetType, targetId).then((res) => setCount(res.count)).catch(() => {});
  }, [targetType, targetId]);
  useEffect(() => {
    if (initialCount !== undefined) setCount(initialCount);
  }, [initialCount]);
  return { open, setOpen, count, refresh };
}

/* right-side vertical action rail — the most recognizable feed-native
 * interaction pattern there is, adapted to commerce: save, comment, share, buy */
function ActionRail({ onSave, onShare, onComment, commentCount, liked, likeCount, buyHref, buyLabel, external }: {
  onSave: () => void; onShare: () => void; onComment?: () => void; commentCount?: number;
  liked?: boolean; likeCount?: number | null;
  buyHref: string; buyLabel: string; external?: boolean;
}) {
  const [saved, setSaved] = useState(false);
  const isLiked = liked ?? saved;
  const btn = "flex flex-col items-center gap-1 text-white/90 hover:text-emerald-300 transition-colors";
  return (
    <div className="absolute right-3 bottom-24 z-20 flex flex-col items-center gap-5">
      <button aria-label="save" className={btn} onClick={() => { setSaved(!saved); onSave(); }}>
        <span className={`text-3xl drop-shadow-[0_0_8px_rgba(16,185,129,0.6)] transition-transform ${isLiked ? "scale-125 text-red-400" : ""}`}>
          {isLiked ? "♥" : "♡"}
        </span>
        <span className="text-[10px] uppercase tracking-wider opacity-80">
          {likeCount != null && likeCount > 0 ? likeCount : "save"}
        </span>
      </button>
      {onComment && (
        <button aria-label="comments" className={btn} onClick={onComment}>
          <span className="text-2xl drop-shadow-[0_0_8px_rgba(16,185,129,0.5)]">💬</span>
          <span className="text-[10px] uppercase tracking-wider opacity-80">
            {commentCount != null && commentCount > 0 ? commentCount : "comment"}
          </span>
        </button>
      )}
      <button aria-label="share" className={btn} onClick={onShare}>
        <span className="text-2xl drop-shadow-[0_0_8px_rgba(16,185,129,0.5)]">↗</span>
        <span className="text-[10px] uppercase tracking-wider opacity-80">share</span>
      </button>
      <Link href={buyHref} target={external ? "_blank" : undefined} rel={external ? "noopener noreferrer" : undefined}
        className="flex flex-col items-center gap-1 group">
        <span className="flex h-14 w-14 items-center justify-center rounded-full bg-emerald-500 text-black text-2xl font-black shadow-[0_0_30px_rgba(16,185,129,0.55)] group-hover:bg-emerald-400 group-hover:scale-105 transition-all">
          $
        </span>
        <span className="text-[10px] uppercase tracking-wider text-emerald-300 font-bold">{buyLabel}</span>
      </Link>
    </div>
  );
}

/* motion-first card media — the TikTok pattern exactly: autoplay muted, loop,
 * tap for sound. the voiceover track (seller's own voice) plays in sync under
 * the video when both exist; for still-photo listings the voiceover plays over
 * the photo the same way. browsers lock sound until first interaction — the
 * unmute button IS the interaction. */
function CardMotion({ videoUrl, voiceoverUrl, posterSrc, alt }: {
  videoUrl: string | null; voiceoverUrl: string | null; posterSrc: string | null; alt: string;
}) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const audioRef = useRef<HTMLAudioElement>(null);
  const [soundOn, setSoundOn] = useState(false);
  const hasSound = Boolean(videoUrl || voiceoverUrl);

  useEffect(() => {
    const v = videoRef.current;
    if (v) { v.muted = true; v.play().catch(() => {}); }
  }, [videoUrl]);

  function toggleSound(e: React.MouseEvent) {
    e.stopPropagation();
    const v = videoRef.current;
    const a = audioRef.current;
    if (!soundOn) {
      if (v) { v.muted = false; v.volume = 1; v.play().catch(() => {}); }
      if (a) { a.volume = v ? 0.9 : 1; a.play().catch(() => {}); }
      setSoundOn(true);
    } else {
      if (v) v.muted = true;
      if (a) a.pause();
      setSoundOn(false);
    }
  }

  return (
    <>
      {videoUrl ? (
        <video ref={videoRef} src={videoUrl} poster={posterSrc || undefined}
          className="absolute inset-0 h-full w-full object-cover" loop playsInline muted autoPlay preload="metadata" />
      ) : posterSrc ? (
        <FeedMedia src={posterSrc} alt={alt} zoomSecs={14} />
      ) : (
        <div className="absolute inset-0 bg-gradient-to-br from-emerald-950 via-zinc-900 to-black" />
      )}
      {voiceoverUrl && <audio ref={audioRef} src={voiceoverUrl} loop preload="none" />}
      {hasSound && (
        <button onClick={toggleSound} aria-label={soundOn ? "mute" : "tap for sound"}
          className="absolute top-20 right-4 z-20 flex h-9 w-9 items-center justify-center rounded-full bg-black/60 border border-white/20 text-sm text-white backdrop-blur hover:border-emerald-400/60">
          {soundOn ? "🔊" : "🔇"}
        </button>
      )}
      {!soundOn && voiceoverUrl && !videoUrl && (
        <span className="absolute top-[7.5rem] right-4 z-20 text-[9px] text-white/70 uppercase tracking-widest">voiceover</span>
      )}
    </>
  );
}

/* feed shuffle — ranked, not random, never identical. quality tiers keep the
 * best deals floating up; a per-session seed shuffles within tiers so no two
 * visits match. category diversity: same-category cards never run adjacent
 * when the pool allows it — the sunglasses-wall fix. freshness nudges newer
 * detections upward inside their tier. */
function mulberry32(seed: number) {
  return () => {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function tieredShuffle<T>(
  arr: T[],
  score: (x: T) => number,
  categoryOf: (x: T) => string,
  seed: number,
): T[] {
  const rnd = mulberry32(seed);
  const sorted = [...arr].sort((a, b) => score(b) - score(a));
  const W = 5;
  const windowed: T[] = [];
  for (let i = 0; i < sorted.length; i += W) {
    const win = sorted.slice(i, i + W);
    for (let j = win.length - 1; j > 0; j--) {
      const k = Math.floor(rnd() * (j + 1));
      [win[j], win[k]] = [win[k], win[j]];
    }
    windowed.push(...win);
  }
  for (let i = 1; i < windowed.length; i++) {
    const cat = categoryOf(windowed[i]);
    if (!cat || cat !== categoryOf(windowed[i - 1])) continue;
    for (let j = i + 1; j < Math.min(i + 8, windowed.length); j++) {
      if (categoryOf(windowed[j]) !== cat) {
        [windowed[i], windowed[j]] = [windowed[j], windowed[i]];
        break;
      }
    }
  }
  return windowed;
}

function MarketplaceCard({ item, likeCount, commentCount }: { item: MarketplaceItem; likeCount?: number; commentCount?: number }) {
  const comments = useComments("item", item.id, commentCount);
  const likes = useLikes("item", item.id, likeCount);
  const photo = item.photos?.[0] ? marketplacePhotoUrl(item.photos[0]) : null;
  const videoUrl = item.videoUrl ? marketplacePhotoUrl(item.videoUrl) : null;
  const voiceoverUrl = item.voiceoverUrl ? marketplacePhotoUrl(item.voiceoverUrl) : null;
  const url = `/marketplace/item/${item.id}`;
  return (
    <div className="relative h-full w-full overflow-hidden bg-black">
      <CardMotion videoUrl={videoUrl} voiceoverUrl={voiceoverUrl} posterSrc={photo} alt={item.title} />
      {/* scrim — type floats on the product, never beside it */}
      <div className="absolute inset-x-0 bottom-0 h-2/3 bg-gradient-to-t from-black via-black/55 to-transparent pointer-events-none" />

      {item.boosted && (
        <span className="absolute top-20 left-4 z-20 rounded-full border border-emerald-400/40 bg-black/60 px-2.5 py-1 text-[10px] uppercase tracking-widest text-emerald-300 backdrop-blur">
          Sponsored
        </span>
      )}

      <ActionRail
        onSave={() => { likes.toggle(); }}
        liked={likes.liked}
        likeCount={likes.count}
        onShare={() => shareOrCopy(item.title, `${window.location.origin}${url}`)}
        onComment={() => comments.setOpen(true)}
        commentCount={comments.count ?? undefined}
        buyHref={url}
        buyLabel={item.dropAt && new Date(item.dropAt).getTime() > Date.now() ? "soon" : item.saleFormat === "auction" ? "bid" : "buy"}
      />
      {comments.open && (
        <CommentsSheet targetType="item" targetId={item.id}
          onClose={() => comments.setOpen(false)} onPosted={comments.refresh} />
      )}

      <div className="absolute inset-x-0 bottom-0 z-10 px-5 pb-10 pr-20">
        {item.dropAt && new Date(item.dropAt).getTime() > Date.now() && (
          <div className="mb-3">
            <DropCountdown dropAt={item.dropAt} />
          </div>
        )}
        {item.quantity === 1 && (
          <span className="mb-3 inline-flex items-center gap-1.5 rounded-full bg-red-500/15 border border-red-400/30 px-3 py-1 text-xs font-bold text-red-300 animate-pulse">
            ● 1 available — when it&apos;s gone, it&apos;s gone
          </span>
        )}
        <h2 className="text-2xl font-bold leading-tight text-white drop-shadow-lg">{item.title}</h2>
        {item.comps?.median != null && (
          <p className="mt-2 inline-block rounded-full border border-emerald-400/40 bg-emerald-500/10 px-3 py-1 text-xs text-emerald-300 shadow-[0_0_16px_rgba(16,185,129,0.25)] backdrop-blur">
            oracle: sells for ${item.comps.p25?.toFixed(0)}–${item.comps.p75?.toFixed(0)} · median ${item.comps.median.toFixed(0)} · {item.comps.count ?? 0} real comps
          </p>
        )}
        {item.saleFormat === "auction" && item.auction ? (
          <div className="mt-3">
            <div className="flex items-end gap-3">
              <span className="text-5xl font-black tracking-tighter text-white drop-shadow-[0_2px_12px_rgba(0,0,0,0.8)]">
                ${(item.auction.currentBid ?? item.auction.startBid ?? item.price).toFixed(2)}
              </span>
              <span className="pb-1.5 text-xs uppercase tracking-widest text-amber-300 font-bold flex items-center gap-1.5">
                <span className="inline-block w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" />
                live auction{item.auction.bidCount ? ` · ${item.auction.bidCount} bid${item.auction.bidCount === 1 ? "" : "s"}` : " · opening"}
              </span>
            </div>
            {item.comps?.median != null && (item.auction.currentBid ?? item.auction.startBid ?? 0) < item.comps.median && (
              <p className="mt-1.5 text-xs text-emerald-300 font-semibold">
                still {(100 - ((item.auction.currentBid ?? item.auction.startBid ?? 0) / item.comps.median) * 100).toFixed(0)}% under market — the oracle is watching
              </p>
            )}
          </div>
        ) : (
          <div className="mt-3 flex items-end gap-3">
            <span className="text-5xl font-black tracking-tighter text-white drop-shadow-[0_2px_12px_rgba(0,0,0,0.8)]">
              ${item.price.toFixed(2)}
            </span>
            <span className="pb-1.5 text-xs uppercase tracking-widest text-emerald-300 font-bold">30-day returns</span>
          </div>
        )}
        <p className="mt-1 text-[11px] uppercase tracking-widest text-white/40">sold by a huntr · shipped in 2 days</p>
      </div>
    </div>
  );
}

function DealCard({ deal, likeCount, commentCount }: { deal: ArbitrageDeal; likeCount?: number; commentCount?: number }) {
  const comments = useComments("deal", deal.id, commentCount);
  const likes = useLikes("deal", deal.id, likeCount);
  const pct = discountPercent(deal);
  return (
    <div className="relative h-full w-full overflow-hidden bg-black">
      {deal.image_url ? (
        <FeedMedia src={deal.image_url} alt={deal.title} zoomSecs={16} />
      ) : (
        <div className="absolute inset-0 bg-gradient-to-br from-zinc-900 via-zinc-950 to-black" />
      )}
      <div className="absolute inset-x-0 bottom-0 h-2/3 bg-gradient-to-t from-black via-black/55 to-transparent pointer-events-none" />

      <ActionRail
        onSave={() => { likes.toggle(); }}
        liked={likes.liked}
        likeCount={likes.count}
        onShare={() => shareOrCopy(deal.title, deal.buy_url || window.location.origin)}
        onComment={() => comments.setOpen(true)}
        commentCount={comments.count ?? undefined}
        buyHref={deal.buy_url || "/deals"}
        buyLabel="get it"
        external
      />
      {comments.open && (
        <CommentsSheet targetType="deal" targetId={deal.id}
          onClose={() => comments.setOpen(false)} onPosted={comments.refresh} />
      )}

      <div className="absolute inset-x-0 bottom-0 z-10 px-5 pb-10 pr-20">
        {pct > 0 && (
          <span className="mb-3 inline-block rounded-full bg-emerald-500 px-3 py-1 text-sm font-black text-black shadow-[0_0_24px_rgba(16,185,129,0.6)]">
            −{pct}%
          </span>
        )}
        <h2 className="text-xl font-bold leading-snug text-white/95 drop-shadow-lg line-clamp-3">{deal.title}</h2>
        <div className="mt-3 flex items-end gap-3">
          <span className="text-5xl font-black tracking-tighter text-white">${deal.buy_price.toFixed(2)}</span>
          {deal.historical_avg != null && deal.historical_avg > deal.buy_price && (
            <span className="pb-2 text-lg text-white/40 line-through">${deal.historical_avg.toFixed(2)}</span>
          )}
        </div>
        <p className="mt-1 text-[11px] uppercase tracking-widest text-white/40">
          curbside find · via {deal.retailer || "partner retail"}
        </p>
      </div>
    </div>
  );
}

function ManifestoCard() {
  return (
    <div className="relative flex h-full w-full flex-col items-center justify-center overflow-hidden bg-black px-8 text-center">
      {/* neon atmosphere — the future has a color temperature */}
      <div className="pointer-events-none absolute -top-32 left-1/2 h-96 w-96 -translate-x-1/2 rounded-full bg-emerald-500/20 blur-[120px]" />
      <div className="pointer-events-none absolute bottom-0 right-0 h-72 w-72 rounded-full bg-emerald-400/10 blur-[100px]" />

      {/* the fox — front and center on card zero */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/logos/wordmark-dark%404x.png" alt="BargainHuntrs" width={287} height={71}
        className="h-14 w-auto drop-shadow-[0_0_24px_rgba(16,185,129,0.45)]" />
      <h1 className="mt-6 text-5xl font-black leading-[1.05] tracking-tighter text-white sm:text-6xl">
        Find deals<br />and more.<br />
        <span className="text-emerald-400 drop-shadow-[0_0_24px_rgba(16,185,129,0.7)]">Start shopping now.</span>
      </h1>
      <p className="mt-6 max-w-sm text-base leading-relaxed text-white/60">
        Real finds from real hunters. Priced by the oracle against real sold comps —
        shown openly on every listing. 30-day returns, any reason.
        No rent, no listing fees, no games.
      </p>
      <div className="mt-10 flex flex-col items-center gap-2 text-emerald-300">
        <span className="text-xs uppercase tracking-widest">scroll — you&apos;re already inside</span>
        <span className="animate-bounce text-2xl">↓</span>
      </div>
    </div>
  );
}

function ExploreCard() {
  const links = [
    ["/marketplace", "the marketplace — buy from hunters"],
    ["/sell", "sell your finds — keep 90%"],
    ["/deals", "today's curated deals"],
    ["/lens", "scan anything, know its worth"],
  ];
  return (
    <div className="relative flex h-full w-full flex-col items-center justify-center bg-black px-8">
      <div className="pointer-events-none absolute top-0 left-0 h-72 w-72 rounded-full bg-emerald-500/15 blur-[110px]" />
      <h2 className="text-3xl font-black tracking-tighter text-white">Go deeper</h2>
      <div className="mt-8 flex w-full max-w-xs flex-col gap-3">
        {links.map(([href, label]) => (
          <Link key={href} href={href}
            className="rounded-2xl border border-emerald-400/25 bg-emerald-500/5 px-5 py-4 text-left text-sm font-bold text-emerald-200 backdrop-blur transition-all hover:border-emerald-400/60 hover:bg-emerald-500/15 hover:shadow-[0_0_28px_rgba(16,185,129,0.25)]">
            {label} →
          </Link>
        ))}
      </div>
      <p className="mt-10 text-[11px] uppercase tracking-widest text-white/30">the end of the feed is never the end — new finds daily</p>
    </div>
  );
}

/* ---------- desktop chrome: the monetization rails ---------- */

const NAV_LINKS: [string, string, string][] = [
  ["/", "⌂", "shop now"],
  ["/marketplace", "◈", "marketplace"],
  ["/sell", "$", "sellers"],
  ["/deals", "◉", "deals"],
  ["/lens", "⌕", "scan"],
  ["/watching", "♡", "price alerts"],
  ["/stores", "▦", "stores"],
  ["/categories", "☰", "categories"],
];

const STORE_LINKS: [string, string][] = [
  ["amazon", "Amazon"],
  ["walmart", "Walmart"],
  ["target", "Target"],
  ["ebay", "eBay"],
  ["macys", "Macy's"],
  ["kohls", "Kohl's"],
  ["newegg", "Newegg"],
  ["sams-club", "Sam's Club"],
  ["dicks-sporting-goods", "Dick's"],
  ["wayfair", "Wayfair"],
];

function LeftRail() {
  return (
    <aside className="hidden lg:flex h-full w-60 flex-col border-r border-zinc-800/80 bg-zinc-950/95 px-4 py-5 overflow-y-auto">
      <p className="px-2 text-[10px] font-bold uppercase tracking-[0.25em] text-emerald-400/80">hunt</p>
      <nav className="mt-2 flex flex-col">
        {NAV_LINKS.map(([href, icon, label]) => (
          <Link key={href} href={href}
            className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-semibold text-zinc-300 hover:bg-emerald-500/10 hover:text-emerald-300 transition-colors">
            <span className="w-5 text-center text-base text-emerald-400/90">{icon}</span>
            {label}
          </Link>
        ))}
      </nav>
      <p className="mt-6 px-2 text-[10px] font-bold uppercase tracking-[0.25em] text-emerald-400/80">shop by store</p>
      <nav className="mt-2 flex flex-col">
        {STORE_LINKS.map(([slug, label]) => (
          <Link key={slug} href={`/stores/${slug}`}
            className="rounded-lg px-3 py-1.5 text-sm text-zinc-400 hover:bg-zinc-800/60 hover:text-zinc-100 transition-colors">
            {label}
          </Link>
        ))}
      </nav>
      <div className="mt-auto pt-6">
        <Link href="/sell"
          className="block rounded-2xl border border-emerald-400/30 bg-emerald-500/10 p-4 text-center shadow-[0_0_24px_rgba(16,185,129,0.15)] hover:bg-emerald-500/20 transition-colors">
          <p className="text-sm font-black text-emerald-300">got a find?</p>
          <p className="mt-1 text-xs text-zinc-400">list it in 60 seconds —<br />you keep 90%</p>
        </Link>
      </div>
    </aside>
  );
}

function RailDealCard({ deal }: { deal: ArbitrageDeal }) {
  const pct = discountPercent(deal);
  return (
    <a href={deal.buy_url || "/deals"} target="_blank" rel="noopener noreferrer"
      className="group flex gap-3 rounded-xl border border-zinc-800 bg-zinc-900/60 p-3 hover:border-emerald-400/40 hover:bg-zinc-900 transition-colors">
      {deal.image_url && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={deal.image_url} alt="" referrerPolicy="no-referrer"
          className="h-14 w-14 shrink-0 rounded-lg bg-white object-contain" />
      )}
      <div className="min-w-0">
        <p className="line-clamp-2 text-xs font-semibold leading-snug text-zinc-200 group-hover:text-white">{deal.title}</p>
        <div className="mt-1 flex items-baseline gap-2">
          <span className="text-sm font-black text-emerald-400">${deal.buy_price.toFixed(2)}</span>
          {pct > 0 && <span className="text-[10px] font-bold text-emerald-500/80">−{pct}%</span>}
        </div>
        <p className="mt-0.5 text-[10px] uppercase tracking-wider text-zinc-500">via {deal.retailer || "partner"}</p>
      </div>
    </a>
  );
}

function RightRail({ deals }: { deals: ArbitrageDeal[] }) {
  const top = deals.slice(0, 6);
  return (
    <aside className="hidden lg:flex h-full w-72 flex-col border-l border-zinc-800/80 bg-zinc-950/95 px-4 py-5 overflow-y-auto">
      <div className="flex items-baseline justify-between px-1">
        <p className="text-[10px] font-bold uppercase tracking-[0.25em] text-emerald-400/80">hot right now</p>
        <Link href="/deals" className="text-[10px] font-bold uppercase tracking-wider text-zinc-500 hover:text-emerald-300">all →</Link>
      </div>
      <div className="mt-3 flex flex-col gap-2.5">
        {top.map((d, i) => <RailDealCard key={d.id ?? i} deal={d} />)}
        {top.length === 0 && (
          <p className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4 text-xs text-zinc-500">
            scanning the retail internet — fresh deals land here throughout the day.
          </p>
        )}
      </div>

      {/* house ads — owned inventory, always filled */}
      <Link href="/lens"
        className="mt-5 block rounded-2xl border border-emerald-400/30 bg-gradient-to-br from-emerald-500/15 to-transparent p-4 hover:border-emerald-400/60 transition-colors">
        <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-400/70">scan</p>
        <p className="mt-1 text-sm font-black text-white">scan anything.<br />know its worth.</p>
        <p className="mt-1 text-xs text-zinc-400">real sold comps in seconds — before you pay a dime</p>
      </Link>
      <Link href="/marketplace"
        className="mt-3 block rounded-2xl border border-zinc-700/60 bg-zinc-900/60 p-4 hover:border-emerald-400/40 transition-colors">
        <p className="text-[10px] font-bold uppercase tracking-widest text-emerald-400/70">the marketplace</p>
        <p className="mt-1 text-sm font-black text-white">one-of-one finds<br />from real hunters</p>
        <p className="mt-1 text-xs text-zinc-400">oracle-priced · 30-day returns, any reason</p>
      </Link>

      <p className="mt-auto pt-5 text-center text-[10px] leading-relaxed text-zinc-600">
        partner links — we may earn a commission.<br />never changes the price you pay.
      </p>
    </aside>
  );
}

type FeedFilter = { kind: "all" } | { kind: "hot_deals" } | { kind: "finds" } | { kind: "category"; category: string };

export default function HomeFeed() {
  const [entries, setEntries] = useState<FeedEntry[]>([{ kind: "manifesto" }, { kind: "explore" }]);
  /* batched social proof — two requests per feed load total, not two per card */
  const [socialLikes, setSocialLikes] = useState<Record<string, { total: number; recent: number }>>({});
  const [socialComments, setSocialComments] = useState<Record<string, number>>({});
  const [railDeals, setRailDeals] = useState<ArbitrageDeal[]>([]);
  const [filter, setFilter] = useState<FeedFilter>({ kind: "all" });
  const [categories, setCategories] = useState<string[]>([]);
  const [autoplay, setAutoplay] = useState(false);

  useEffect(() => {
    // owner directive 2027-01-01: autoplay is OFF unless the user opts in.
    setAutoplay(localStorage.getItem("bargain_feed_autoplay") === "on");
  }, []);

  function toggleAutoplay() {
    setAutoplay((prev) => {
      const next = !prev;
      localStorage.setItem("bargain_feed_autoplay", next ? "on" : "off");
      return next;
    });
  }

  // the interval reads through a ref so the timer never goes stale
  const autoplayRef = useRef(autoplay);
  useEffect(() => { autoplayRef.current = autoplay; }, [autoplay]);

  useEffect(() => {
    Promise.allSettled([browseMarketplace(), getPublicDeals(40, 0)]).then(([items, deals]) => {
      const feed: FeedEntry[] = [{ kind: "manifesto" }];
      const its = items.status === "fulfilled" ? items.value : [];
      // quality gate: the feed is only as good as its weakest card. scraper
      // artifacts ("At least"), dead media, and fragment titles never render —
      // a shorter excellent feed beats a long broken one.
      const dls = (deals.status === "fulfilled" ? deals.value : []).filter((d) =>
        (d.title || "").trim().length >= 20 &&
        !!d.image_url &&
        d.buy_price > 0
      );
      // hot rail = momentum × quality. like velocity (last 24h, log-scaled so
      // brigading hits diminishing returns) is the 'hot' signal; discount depth
      // is the objective floor that carries ranking before the crowd arrives.
      const hotScore = (d: ArbitrageDeal, likes?: { total: number; recent: number }) => {
        const velocity = likes ? Math.log1p(likes.recent) * 30 + Math.log1p(likes.total) * 5 : 0;
        return velocity + discountPercent(d);
      };
      setRailDeals([...dls].sort((a, b) => discountPercent(b) - discountPercent(a)));
      batchFeedLikes("deal", dls.map((d) => d.id).filter(Boolean)).then((counts) => {
        setSocialLikes((prev) => ({ ...prev, ...counts }));
        setRailDeals([...dls].sort((a, b) => hotScore(b, counts[b.id]) - hotScore(a, counts[a.id])));
      }).catch(() => { /* discount ordering stands */});
      // the anti-blast batch: every card's like/comment count arrives in one
      // request per kind per type instead of one request per card per kind.
      const itemIds = its.map((x) => x.id).filter(Boolean);
      const dealIds = dls.map((x) => x.id).filter(Boolean);
      if (itemIds.length) {
        batchFeedLikes("item", itemIds).then((c) => setSocialLikes((prev) => ({ ...prev, ...c }))).catch(() => {});
        batchFeedComments("item", itemIds).then((c) => setSocialComments((prev) => ({ ...prev, ...c }))).catch(() => {});
      }
      if (dealIds.length) {
        batchFeedComments("deal", dealIds).then((c) => setSocialComments((prev) => ({ ...prev, ...c }))).catch(() => {});
      }
      // filter chips derive from what's actually in the feed — never a dead category
      for (const it of its) { it.category = cleanCategory(it.category || ""); }
      for (const d of dls) { d.category = cleanCategory(d.category || ""); }
      const catCounts = new Map<string, number>();
      for (const it of its) { const c = it.category; if (c) catCounts.set(c, (catCounts.get(c) ?? 0) + 1); }
      for (const d of dls) { const c = d.category; if (c) catCounts.set(c, (catCounts.get(c) ?? 0) + 2); }
      setCategories([...catCounts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 4).map(([c]) => c));
      // the session seed — every visit shuffles differently. deals are
      // quality-tiered (discount depth + freshness decay) then shuffled
      // within tiers; marketplace items interleave at varied intervals so
      // the rhythm itself stops being predictable.
      const seed = (Date.now() ^ (Math.random() * 0xffffffff)) | 0;
      const dealScore = (d: ArbitrageDeal) => {
        const ageH = d.detected_at ? (Date.now() - new Date(d.detected_at).getTime()) / 3600000 : 72;
        const freshness = Math.max(0, 20 - ageH * 0.4); // decays to zero over ~2 days
        return discountPercent(d) + freshness;
      };
      const shuffledDeals = tieredShuffle(dls, dealScore, (d) => (d.category || "").trim().toLowerCase(), seed);
      const shuffledItems = tieredShuffle(its, () => 1, (x) => (x.category || "").trim().toLowerCase(), seed ^ 0x9e3779b9);
      const srnd = mulberry32(seed ^ 0x51f15e);
      let di = 0;
      let ii = 0;
      // marketplace first — the vision is the headline; deals fill the gaps
      // at irregular intervals (2–4 cards) so the feed rhythm varies per session
      while (ii < shuffledItems.length || di < shuffledDeals.length) {
        if (ii < shuffledItems.length) feed.push({ kind: "item", item: shuffledItems[ii++] });
        const gap = 2 + Math.floor(srnd() * 3);
        for (let g = 0; g < gap && di < shuffledDeals.length; g++) {
          feed.push({ kind: "deal", deal: shuffledDeals[di++] });
        }
        if (ii >= shuffledItems.length && di < shuffledDeals.length) {
          while (di < shuffledDeals.length) feed.push({ kind: "deal", deal: shuffledDeals[di++] });
        }
      }
      feed.push({ kind: "explore" });
      setEntries(feed);
    });
  }, []);

  /* autoplay — owner directive: the feed advances on its own by default,
   * like a TV channel you're already watching. Any manual scroll, wheel,
   * touch, or keypress hands control to the user; after 10s of stillness
   * the autopilot resumes. Stops at the end of the feed. */
  useEffect(() => {
    const container = document.getElementById("home-feed");
    if (!container) return;
    let userHoldUntil = 0;
    const HOLD_MS = 10000;
    const INTERVAL_MS = 9000;

    const hold = () => { userHoldUntil = Date.now() + HOLD_MS; };
    container.addEventListener("wheel", hold, { passive: true });
    container.addEventListener("touchstart", hold, { passive: true });
    window.addEventListener("keydown", hold);

    const timer = setInterval(() => {
      if (document.hidden) return;
      if (!autoplayRef.current) return;
      if (Date.now() < userHoldUntil) return;
      const atEnd = container.scrollTop + container.clientHeight >= container.scrollHeight - 8;
      if (atEnd) return;
      container.scrollBy({ top: container.clientHeight, behavior: "smooth" });
    }, INTERVAL_MS);

    return () => {
      clearInterval(timer);
      container.removeEventListener("wheel", hold);
      container.removeEventListener("touchstart", hold);
      window.removeEventListener("keydown", hold);
    };
  }, [entries.length]);

  const goNext = useCallback(() => {
    const container = document.getElementById("home-feed");
    if (container) container.scrollBy({ top: container.clientHeight, behavior: "smooth" });
  }, []);

  /* the filter lens — manifesto only in the unfiltered stream, explore always
   * last. hot deals re-sort deepest-first so the chip means something. */
  const visibleEntries: FeedEntry[] = (() => {
    const core = entries.filter((e) => {
      if (e.kind === "manifesto") return filter.kind === "all";
      if (e.kind === "explore") return false; // re-appended at the end
      if (filter.kind === "all") return true;
      if (filter.kind === "hot_deals") return e.kind === "deal";
      if (filter.kind === "finds") return e.kind === "item";
      if (filter.kind === "category") {
        const c = e.kind === "item" ? e.item.category : e.deal.category;
        return (c || "").trim().toLowerCase() === filter.category;
      }
      return true;
    });
    if (filter.kind === "hot_deals") {
      core.sort((a, b) => (b.kind === "deal" ? discountPercent(b.deal) : 0) - (a.kind === "deal" ? discountPercent(a.deal) : 0));
    }
    return [...core, { kind: "explore" }];
  })();

  return (
    <div className="fixed inset-0 flex flex-col bg-black text-white">
      {/* Impact site verification (content method) — must stay present */}
      <div style={{ position: "absolute", left: "-9999px", top: "0", fontSize: "1px", color: "#000" }} aria-hidden="true">
        Impact-Site-Verification: c2aacb17-49a0-4116-b515-be1a7e596103
      </div>

      {/* top bar — the fox lockup is the brand again */}
      <header className="z-30 flex shrink-0 items-center justify-between border-b border-zinc-800/60 bg-black/90 px-3 py-2 sm:px-5 sm:py-2.5 backdrop-blur">
        <Link href="/" className="flex items-center">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/logos/wordmark-dark%404x.png" alt="BargainHuntrs" width={287} height={71}
            className="h-6 w-auto sm:h-9 drop-shadow-[0_0_12px_rgba(16,185,129,0.45)]" />
        </Link>
        <nav className="flex items-center gap-2.5 text-[11px] font-bold uppercase tracking-wider sm:gap-4 sm:text-xs">
          <Link href="/sell" className="rounded-full bg-emerald-500 px-3 py-1.5 text-black shadow-[0_0_20px_rgba(16,185,129,0.5)] hover:bg-emerald-400 transition-colors sm:px-4 sm:py-2">
            sellers
          </Link>
          <Link href="/login" className="text-white/70 hover:text-white transition-colors">sign in</Link>
        </nav>
      </header>

      {/* three-column body: rails on desktop, pure feed on mobile */}
      <div className="flex min-h-0 flex-1">
        <LeftRail />

        {/* tap anywhere on empty feed space advances — mobile-feed muscle memory */}
        <main id="home-feed" onClick={(e) => { if (e.target === e.currentTarget) goNext(); }}
          className="relative min-w-0 flex-1 snap-y snap-mandatory overflow-y-scroll scroll-smooth">
          {/* filter chips — sticky over the feed, IG-style. no dead ends:
              category chips only exist for things actually in the feed */}
          <div className="sticky top-0 z-30 flex gap-2 overflow-x-auto px-3 py-2 sm:px-4 sm:py-2.5 bg-gradient-to-b from-black via-black/85 to-transparent [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
            <form onSubmit={(e) => {
              e.preventDefault();
              const v = (new FormData(e.currentTarget).get("q") || "").toString().trim();
              if (v.length >= 2) window.location.href = `/search?q=${encodeURIComponent(v)}`;
            }} className="shrink-0">
              <input name="q" placeholder="⌕"
                className="w-10 focus:w-40 sm:w-28 sm:focus:w-44 transition-all rounded-full px-3 py-1.5 text-xs font-bold bg-zinc-900/80 text-white border border-zinc-700/60 placeholder:text-zinc-400 focus:outline-none focus:border-emerald-400/60" />
            </form>
            {([
              { key: "all", label: "for you", active: filter.kind === "all", apply: { kind: "all" } as FeedFilter },
              { key: "hot", label: "🔥 hot deals", active: filter.kind === "hot_deals", apply: { kind: "hot_deals" } as FeedFilter },
              { key: "finds", label: "hunter finds", active: filter.kind === "finds", apply: { kind: "finds" } as FeedFilter },
              ...categories.map((c) => ({
                key: `cat-${c}`, label: c, active: filter.kind === "category" && filter.category === c,
                apply: { kind: "category", category: c } as FeedFilter,
              })),
            ]).map((chip) => (
              <button key={chip.key}
                onClick={() => {
                  setFilter(chip.apply);
                  const el = document.getElementById("home-feed");
                  if (el) el.scrollTo({ top: 0 });
                }}
                className={`shrink-0 rounded-full px-4 py-1.5 text-xs font-bold uppercase tracking-wider transition-colors ${
                  chip.active
                    ? "bg-emerald-500 text-black shadow-[0_0_16px_rgba(16,185,129,0.5)]"
                    : "bg-zinc-900/80 text-zinc-300 border border-zinc-700/60 hover:border-emerald-400/50 hover:text-white"
                }`}>
                {chip.label}
              </button>
            ))}
          </div>
          {/* autoplay master switch — floats over the feed, bottom-left */}
          <button onClick={toggleAutoplay} aria-label={autoplay ? "pause autoplay" : "resume autoplay"}
            className="sticky bottom-4 left-4 z-30 ml-4 -mt-14 flex h-9 items-center gap-1.5 rounded-full px-3 text-[11px] font-semibold bg-zinc-900/85 border border-zinc-700/60 text-lg text-white/85 backdrop-blur hover:border-emerald-400/50 hover:text-emerald-300 transition-colors"
            title={autoplay ? "autoplay on — click to pause" : "autoplay off — click to resume"}>
            {autoplay ? "⏸" : "▶"} auto-scroll {autoplay ? "on" : "off"}
          </button>
          {visibleEntries.map((entry, i) => (
            <section key={i} className="flex h-full w-full snap-start snap-always justify-center lg:px-6 lg:py-3">
              {/* TikTok-desktop shape: a phone-width rounded stage floating on black;
                  full-bleed edge-to-edge on mobile where the feed is the whole phone */}
              <div className="relative h-full w-full lg:max-w-[520px] lg:overflow-hidden lg:rounded-3xl lg:ring-1 lg:ring-zinc-800/80 lg:shadow-[0_0_60px_rgba(16,185,129,0.08)]">
                {entry.kind === "manifesto" && <ManifestoCard />}
                {entry.kind === "item" && <MarketplaceCard item={entry.item} likeCount={socialLikes[entry.item.id]?.total} commentCount={socialComments[entry.item.id]} />}
                {entry.kind === "deal" && <DealCard deal={entry.deal} likeCount={socialLikes[entry.deal.id]?.total} commentCount={socialComments[entry.deal.id]} />}
                {entry.kind === "explore" && <ExploreCard />}
              </div>
            </section>
          ))}
        </main>

        <RightRail deals={railDeals} />
      </div>

      {/* SEO layer — the marketing copy stays in the document for crawlers,
          visually absent because the feed IS the message now */}
      <div className="sr-only">
        <h2>BargainHuntrs — the feed-first marketplace</h2>
        <p>
          Discover deals, discounts, clearance items and one-of-one finds from independent hunters.
          Every marketplace listing is priced against real sold comps shown openly, covered by 30-day
          any-reason returns, and shipped within two business days. Sellers keep 90% with no rent and
          no listing fees. Track prices, scan items with your camera, and flip with the arbitrage brain.
        </p>
      </div>
    </div>
  );
}

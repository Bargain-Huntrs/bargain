// Curated merchant registry for /stores/[slug] SEO pages.
//
// Each entry turns a bare deal grid into a real page: unique copy, buying
// tips, FAQ JSON-LD. `retailers` lists the API retailer keys that should
// feed the page (deals merge across keys). `network`/`programStatus`
// document how clicks monetize so future agents know which merchants pay
// out and which need program joins (see .devin/NEEDS_HUMAN.md).

export type MerchantStatus = "joined" | "joinable" | "direct" | "none";

export interface Merchant {
  slug: string; // URL slug — must match retailerSlug() output
  name: string;
  retailers: string[]; // API retailer keys feeding this page
  network: "amazon" | "impact" | "cj" | "awin" | "rakuten" | "epn" | "own" | "none";
  programStatus: MerchantStatus;
  category: string;
  tagline: string;
  about: string[]; // unique paragraphs — the substance that keeps the page from being thin
  tips: string[];
  faqs: { q: string; a: string }[];
}

export const MERCHANTS: Record<string, Merchant> = {
  amazon: {
    slug: "amazon",
    name: "Amazon",
    retailers: ["amazon"],
    network: "amazon",
    programStatus: "joined",
    category: "Marketplace",
    tagline: "The biggest deal surface on earth — if you know where the markdowns hide.",
    about: [
      "Amazon's list price is rarely the real price. The same product can swing 20-40% over a few weeks, and the deepest discounts hide behind three surfaces most shoppers never check: Lightning Deals (time-boxed, limited-stock offers that expire in hours), Amazon Warehouse (open-box and returned items graded by condition at steep markdowns), and Subscribe & Save (5-15% off repeat household items, cancellable after the first delivery).",
      "Timing matters more than luck. Prime Day in July and Prime Big Deal Days in October are the two biggest sitewide events, but category sales run constantly — electronics dip hardest around new-model launches, and household staples cycle every few weeks. Prices also drop quietly the week after big events when leftover inventory clears.",
      "Our scanners watch price history rather than advertised banners, so the deals below are marked down against their own recent averages — not an inflated 'was' price the seller typed in. When a third-party seller is involved, check the seller rating and ship-from location before checkout; the best price on paper isn't always the best buy.",
    ],
    tips: [
      "Compare the Lightning Deal price against the item's 90-day average — not every lightning deal is actually a deal.",
      "Amazon Warehouse items graded 'Like New' are usually open-box returns at 20-30% off with the same return policy.",
      "Add items to your cart and check back during Prime Day / Big Deal Days — saved items surface price drops fastest.",
    ],
    faqs: [
      {
        q: "Does Amazon have promo codes?",
        a: "Rarely for products — most Amazon discounts are automatic markdowns, Lightning Deals, or clip coupons shown on the product page. Codes circulate mostly for Amazon services (Audible, subscriptions) rather than goods.",
      },
      {
        q: "When are Amazon's biggest sales?",
        a: "Prime Day (July) and Prime Big Deal Days (October) are the tentpoles, followed by Black Friday/Cyber Monday week. Deep discounts also appear unannounced — that's why tracking beats waiting for events.",
      },
      {
        q: "Are 'was' prices on Amazon real?",
        a: "Not always. List prices can be set by sellers. We compare current prices to the item's actual recent price history so the discount percentages you see here reflect a real markdown.",
      },
    ],
  },

  walmart: {
    slug: "walmart",
    name: "Walmart",
    retailers: ["walmart"],
    network: "impact",
    programStatus: "joined",
    category: "Big Box",
    tagline: "Rollbacks, flash deals, and the most aggressive clearance cadence in retail.",
    about: [
      "Walmart's deal engine runs on three rhythms. Rollbacks are the flagship markdown — flagged right on the product page and usually lasting weeks. Flash Deals are shorter online-only drops, often 24-72 hours, that tend to hit electronics, toys, and seasonal items. And clearance is continuous: stores and the website mark down overstock constantly, with the online clearance section refreshed most heavily at month-end and season changes.",
      "Walmart+ members get early access to the biggest drops — Black Friday deals typically open to members hours before everyone else, which is when the doorbusters actually sell out. Free shipping on most items doesn't require the membership, but early access is the real deal-hunting perk.",
      "Watch third-party sellers on Walmart Marketplace the same way you'd vet Amazon sellers: 'Sold and shipped by Walmart' is the safe default, while marketplace sellers vary. The Rollback and clearance filters on our feed below already screen for real markdowns versus each item's price history.",
    ],
    tips: [
      "Sort clearance by biggest percentage drop — Walmart's online clearance goes deeper than in-store tags because it clears distribution-center stock.",
      "Major events (Black Friday, Walmart+ Week) open early for Walmart+ members — the best SKUs are gone before the public window.",
      "Check the pickup option: some clearance prices are cheaper for in-store pickup than shipped.",
    ],
    faqs: [
      {
        q: "How often does Walmart update deals?",
        a: "New Rollbacks and Flash Deals appear daily, with the largest drops around holidays and Walmart+ member events. Our feed refreshes continuously as new markdowns are detected.",
      },
      {
        q: "Does Walmart price match Amazon?",
        a: "Walmart.com will price match identical in-stock items sold and shipped by Amazon at checkout. It has to be the exact same item, size, and color — and marketplace sellers don't count.",
      },
      {
        q: "Do Walmart deals need a membership?",
        a: "No — almost everything is open to all shoppers. Walmart+ mainly adds early access windows for big events, free shipping with no minimum, and fuel discounts.",
      },
    ],
  },

  ador: {
    slug: "ador",
    name: "ADOR",
    retailers: ["ador"],
    network: "impact",
    programStatus: "joined",
    category: "Fashion",
    tagline: "Boutique women's fashion with constant flash-sale pricing.",
    about: [
      "ADOR is an online women's fashion label — dresses, loungewear, and occasion pieces in the $20-$60 range — that runs one of the most aggressive promo cadences in boutique e-commerce. Sitewide percentage-off codes are the norm rather than the exception, and clearance cycles turn over quickly as new collections land.",
      "The real pricing pattern: list prices are set assuming a discount, so a 'sale' of 30-40% off is closer to everyday pricing, while genuinely strong buys show up in the clearance section at 60%+ off or during stacked-code events where a percent-off code applies to already-reduced items. New customer offers (usually an extra 10-15% for email signup) stack on top in most cases.",
      "Because sizing and return windows matter more for boutique fashion than the sticker price, the deals worth grabbing are on styles you already know fit — checking the size chart per item is worth the extra minute since cuts vary across their dress lines.",
    ],
    tips: [
      "Clearance section first — markdowns past 50% happen weekly as styles rotate out.",
      "Signup codes (email/SMS) usually stack with sitewide sales for the best total discount.",
      "Check the size chart on every item — ADOR cuts aren't consistent across collections.",
    ],
    faqs: [
      {
        q: "Does ADOR have coupon codes?",
        a: "Yes — sitewide percentage codes are frequent, and an email/SMS signup code stacks in most cases. Watch for codes that apply on top of sale prices for the deepest cuts.",
      },
      {
        q: "Is ADOR legit?",
        a: "ADOR is a real boutique fashion retailer shipping from the US. As with any online fashion label, check recent reviews for the specific item and expect standard e-commerce return terms.",
      },
      {
        q: "When does ADOR run its biggest sales?",
        a: "End-of-season clearances and holiday events (Black Friday, Memorial Day, Fourth of July) run deepest, with flash codes appearing most weekends.",
      },
    ],
  },

  target: {
    slug: "target",
    name: "Target",
    retailers: ["target"],
    network: "impact",
    programStatus: "joinable",
    category: "Big Box",
    tagline: "Weekly-ad deals plus Circle offers that stack into real savings.",
    about: [
      "Target discounts come in layers. The weekly ad (running Sunday through Saturday) sets the baseline — buy-one-get-one offers, gift-card-with-purchase bundles, and category sales. On top of that, Target Circle offers add percent-off or dollar-off coupons that clip in the app and stack on ad prices. A RedCard takes another 5% off almost everything, every day.",
      "Clearance is where Target quietly shines. End-cap clearance tags start at 15-30% off and step down week by week — 30%, 50%, sometimes 70% — until the item disappears. Seasonal resets (post-holiday, end of summer, back-to-school) trigger the steepest cuts. Online clearance doesn't always mirror store tags, so both channels are worth watching.",
      "The deal timing to know: gift-card promos on household staples are effectively 15-25% off if you'd shop there anyway; toy and electronics markdowns concentrate around holidays; and Circle Week events (a few times a year) layer extra percentage offers across thousands of items at once.",
    ],
    tips: [
      "Stack: weekly-ad price + Target Circle offer + RedCard 5% is the standard triple-stack.",
      "Gift-card-with-purchase bundles on staples are effectively cash back — treat them like a discount.",
      "Clearance steps down weekly — if an end-cap tag says 30%, check back in 7 days for 50%.",
    ],
    faqs: [
      {
        q: "Do Target Circle offers stack with sale prices?",
        a: "Yes — Circle offers apply on top of weekly-ad and clearance prices, and a RedCard takes another 5% after that. It's one of the most stack-friendly systems in retail.",
      },
      {
        q: "Does Target price match?",
        a: "Target price matches identical items at select competitors (including Amazon and Walmart.com) at checkout or within 14 days of purchase.",
      },
      {
        q: "When is Target's clearance deepest?",
        a: "Post-holiday resets and seasonal transitions — late January, post-Easter, back-to-school, and post-Christmas clearance regularly hit 50-70% off.",
      },
    ],
  },

  lowes: {
    slug: "lowes",
    name: "Lowe's",
    retailers: ["lowes", "lowe's"],
    network: "own",
    programStatus: "joinable",
    category: "Home Improvement",
    tagline: "Appliances, tools, and seasonal markdowns worth timing.",
    about: [
      "Lowe's discount cycle is predictable once you know it. Major appliances go deepest during the big holiday events — Memorial Day, Fourth of July, Labor Day, Black Friday — when bundle rebates and instant savings stack into genuine 30-40% cuts. Tool deals (DeWalt, Craftsman, Kobalt) cluster around Father's Day and the winter holidays.",
      "Clearance tags (the yellow shelf labels in-store, and the clearance section online) mark down overstock continuously. Online clearance often has deeper selection than any single store because it clears regional distribution inventory. 'Was/now' pricing on the site is real — Lowe's publishes both prices — but the best finds are discontinued SKUs at final markdown.",
      "MyLowe's Rewards (free) adds member pricing and points on purchases, and verified military members get an everyday 10% discount — one of the few standing discounts that still exists in big-box retail. Price matching against identical online competitors is honored at checkout.",
    ],
    tips: [
      "Buy big appliances at the four major holiday events — the rebate bundles are where the real money is.",
      "Discontinued-tool clearance hides in the online clearance section — filter by department.",
      "Military members: verify once for the standing everyday discount instead of waiting for sales.",
    ],
    faqs: [
      {
        q: "Does Lowe's price match?",
        a: "Yes — identical in-stock items from major online and local competitors are matched at checkout, including Amazon and HomeDepot.com.",
      },
      {
        q: "Is there a Lowe's military discount?",
        a: "Verified service members get an everyday discount through MyLowe's — enroll online once and it's applied at checkout automatically.",
      },
      {
        q: "When does Lowe's have appliance sales?",
        a: "Memorial Day, July 4th, Labor Day, and Black Friday are the four anchor events, with smaller promos most weekends.",
      },
    ],
  },

  costco: {
    slug: "costco",
    name: "Costco",
    retailers: ["costco"],
    network: "none",
    programStatus: "none",
    category: "Warehouse Club",
    tagline: "No coupons, no promo codes — just price tags that encode the markdowns.",
    about: [
      "Costco runs no coupon codes, no promo emails, no affiliate program — its whole model is thin-margin pricing baked into the shelf price. The savings intel is entirely in the price tag: items ending in .97 are markdowns (the store's way of clearing stock), prices ending in .00 or .88 typically signal manager specials or final clearance, and an asterisk in the corner means the item isn't being reordered — once it's gone, it's gone.",
      "The monthly savings booklet ('Instant Savings') is the closest thing to a sale cycle — new books drop roughly every month with instant rebates applied automatically at checkout, no clipping needed. Online-only items on Costco.com frequently beat warehouse prices on big-ticket categories like furniture and appliances, though some prices embed a shipping markup.",
      "Because Costco never discounts via codes, our tracked Costco deals below are price-drop detections and genuinely marked-down inventory — the .97 endings and disappearing-stock items worth grabbing before they're gone.",
    ],
    tips: [
      ".97 ending = markdown, .00/.88 = final clearance, asterisk = last stock — read the tag before you wait.",
      "Instant Savings booklets rotate monthly — appliances and seasonal gear rotate through on a predictable cadence.",
      "Costco.com sometimes undercuts the warehouse on furniture and appliances — compare both before a big buy.",
    ],
    faqs: [
      {
        q: "Does Costco have coupons?",
        a: "No — Costco has never used coupons or promo codes. The monthly Instant Savings booklet applies discounts automatically at checkout.",
      },
      {
        q: "What does .97 mean on a Costco price tag?",
        a: "It marks a clearance markdown — the item is being discounted to move. Pair it with an asterisk and it means once current stock sells, it's not coming back.",
      },
      {
        q: "Is Costco online pricing the same as in-warehouse?",
        a: "Often not — online prices can be higher (shipping built in) or lower (online-only promos). Big-ticket items are worth checking in both channels.",
      },
    ],
  },

  macys: {
    slug: "macys",
    name: "Macy's",
    retailers: ["macys"],
    network: "cj",
    programStatus: "joinable",
    category: "Department Store",
    tagline: "One Day Sales, Friends & Family events, and deep clearance rotations.",
    about: [
      "Macy's promotion calendar is one of retail's most aggressive. One Day Sales (which actually run two days) hit every few weeks with doorbuster pricing. Friends & Family events offer a flat ~30% off most departments several times a year — the closest thing to a sitewide discount Macy's runs. Star Rewards members earn points toward Star Money, which stacks on top.",
      "The department-store markdown ladder matters here: prices step down through clearance stages until items hit 'Last Act' or final-closeout pricing — often 60-80% below original retail. The catch is size/selection thinning out at each step, so the sweet spot is the second markdown rather than the last.",
      "Exclusions are the fine print that trips people up: most percent-off codes exclude beauty, designer brands, electronics, and doorbusters. The deals below are detected markdowns on real inventory — not inflated-list theater — so the discount shown is against the item's actual recent price.",
    ],
    tips: [
      "Friends & Family (~30% off) is the recurring high-value event — stack it on already-reduced clearance for the deepest totals.",
      "Second markdown is the sweet spot: big cut, decent sizes left. Final closeout means slim pickings.",
      "Read code exclusions — beauty and doorbusters almost always sit out percent-off promos.",
    ],
    faqs: [
      {
        q: "How often does Macy's have sales?",
        a: "Nearly constantly — One Day Sales run every few weeks, Friends & Family several times a year, and clearance rotates continuously.",
      },
      {
        q: "Do Macy's coupons work on clearance?",
        a: "Some do — Friends & Family codes usually apply to clearance, while most percent-off codes exclude doorbusters and beauty. Check the code's exclusion list.",
      },
      {
        q: "What is Macy's Star Rewards?",
        a: "The free loyalty program — members earn points on purchases that convert to Star Money, usable like cash on future orders, stacking with sale prices.",
      },
    ],
  },

  kohls: {
    slug: "kohls",
    name: "Kohl's",
    retailers: ["kohls", "kohl's"],
    network: "impact",
    programStatus: "joinable",
    category: "Department Store",
    tagline: "Kohl's Cash math is the whole game — earn windows are the real sale dates.",
    about: [
      "Kohl's pricing is a system, not a sticker. The core mechanic is Kohl's Cash: during earn windows you collect $10 per $50 spent, redeemable on a later visit. Combined with Kohl's Rewards (5% back as Kohl's Cash on every purchase) and frequent stackable percent-off coupons, the effective discount on a well-timed order regularly reaches 40-50%.",
      "The weekly rhythm: percent-off codes (15%/20%/30% tiers, cardholders usually get the top tier) rotate constantly. The biggest events are the Kohl's Cash earn periods — Black Friday week doubles earn rates, making it the highest-value shopping window of the year. Buying during an earn window and spending the cash on already-clearance items is the standard veteran move.",
      "Watch the exclusions — like most department stores, name brands (Nike, Under Armour, Levi's in some promos) sit out percent-off codes. The deals below track real markdowns on Kohl's inventory, so pair them with a live coupon and an earn window for the full stack.",
    ],
    tips: [
      "Buy during Kohl's Cash earn windows — the $10-per-$50 return is a built-in second discount.",
      "Stack percent-off code + Kohl's Rewards + Kohl's Cash redemption — that's the full triple.",
      "Name-brand exclusions are common; clearance prices still count toward Kohl's Cash earning.",
    ],
    faqs: [
      {
        q: "How does Kohl's Cash work?",
        a: "During earn periods you get $10 Kohl's Cash per $50 spent, redeemable during a later redemption window. It works on nearly everything including clearance — it's effectively a deferred ~20% return.",
      },
      {
        q: "Do Kohl's coupons work on all brands?",
        a: "No — premium brands (Nike, Under Armour, select others) are commonly excluded from percent-off codes. They still earn Kohl's Cash and apply during redemption windows.",
      },
      {
        q: "When is the best time to shop Kohl's?",
        a: "Kohl's Cash earn windows — especially Black Friday week, when earning rates double. Then spend the earned cash on clearance during the redemption period.",
      },
    ],
  },

  ebay: {
    slug: "ebay",
    name: "eBay",
    retailers: ["ebay"],
    network: "epn",
    programStatus: "joinable",
    category: "Marketplace",
    tagline: "Daily Deals, Certified Refurbished, and auction dynamics that reward patience.",
    about: [
      "eBay's deals surface splits into three channels. The Daily Deals page curates discounted new items from vetted sellers — usually electronics, tools, and refurbished gear at real markdowns. eBay Refurbished covers inspected-and-warrantied returns from certified sellers at 30-50% off new. And the auction core still produces the deepest prices when a listing ends at an off-peak hour.",
      "Best Offer is underused leverage — most BIN listings with the option accept 5-15% below ask for a polite offer. For auctions, the math favors patience: listings ending Sunday evening see the most bids, while weekday-morning endings consistently close lower.",
      "Site-wide coupon events (usually 5-20% off select categories or sellers) drop a few times a year and stack on already-low prices — they're announced on the homepage and via email. Authenticity Guarantee on sneakers, watches, and trading cards adds real protection on the categories where counterfeits were historically the risk.",
    ],
    tips: [
      "Bid weekday mornings, not Sunday nights — endings in low-traffic windows close cheaper.",
      "Best Offer below ask by 5-15% is routinely accepted — always try it before paying list.",
      "Certified Refurbished carries a warranty — it beats used-at-your-own-risk pricing once you factor the risk.",
    ],
    faqs: [
      {
        q: "Does eBay have coupon codes?",
        a: "Yes, periodically — site-wide codes for 5-20% off select categories or sellers appear a few times a year and apply at checkout. They're time-limited and category-scoped.",
      },
      {
        q: "Is eBay Refurbished safe?",
        a: "eBay Certified Refurbished items are inspected by vetted sellers and carry a warranty — it's a different risk class than regular used listings.",
      },
      {
        q: "What is eBay's Authenticity Guarantee?",
        a: "Sneakers, watches, trading cards, and select categories route through eBay's authenticators before reaching you — the service is included on qualifying items.",
      },
    ],
  },

  aliexpress: {
    slug: "aliexpress",
    name: "AliExpress",
    retailers: ["aliexpress"],
    network: "cj",
    programStatus: "joined",
    category: "Marketplace",
    tagline: "Stackable coins and coupons — the deepest discounts reward the stack.",
    about: [
      "AliExpress pricing is a stacking game. Store coupons (issued per seller) combine with platform coupons (AliExpress-issued) and coins (earned via daily check-ins and games) — a properly stacked order routinely runs 20-40% below listed price. 'Choice' items add fixed shipping and faster delivery for a small premium that's usually worth it.",
      "The calendar events that matter: the 11.11 Global Shopping Festival (November 11) is the biggest sale of the year by a wide margin, with the Anniversary Sale (March), mid-year sale (June), and Black Friday as secondary peaks. Prices genuinely drop during events — unlike many retailers, base prices are low enough that event cuts produce standout numbers.",
      "The tradeoff is lead time and seller vetting. Shipping runs days-to-weeks depending on fulfillment channel; 'AliExpress Selection' and Choice listings ship fastest. Store ratings above 95% positive with hundreds of orders are the safe floor. Our feed flags markdowns versus recent price history so the discounts shown are real, not list-price theater.",
    ],
    tips: [
      "Stack all three layers: store coupon + platform coupon + coins — check your coupon wallet before checkout.",
      "11.11 is the year's deepest event; prices in the days just before it often inflate to 'discount' from — compare against history.",
      "Filter sellers above ~95% positive with real order counts — the cheapest listing isn't the safest.",
    ],
    faqs: [
      {
        q: "Do AliExpress coupons stack?",
        a: "Yes — store coupons, platform coupons, and coins combine on the same order, which is where the deep effective discounts come from.",
      },
      {
        q: "How long does AliExpress shipping take?",
        a: "Days to a few weeks depending on the fulfillment channel — 'Choice' and selection items arrive fastest. Check the estimated delivery date on each listing.",
      },
      {
        q: "Is AliExpress reliable?",
        a: "The platform's buyer protection covers non-delivery and not-as-described items. Stick to high-rated sellers with order volume and check item reviews with photos.",
      },
    ],
  },

  woot: {
    slug: "woot",
    name: "Woot",
    retailers: ["woot"],
    network: "amazon",
    programStatus: "joined",
    category: "Daily Deals",
    tagline: "One-day-only prices on overstock — blink and they're gone.",
    about: [
      "Woot is Amazon's daily-deal outlet — one of the oldest deal formats on the web. Each day brings a rotating slate of genuinely discounted items (electronics, home goods, apparel, tools) that disappear when the clock runs out or stock does. Prices are typically clearance-level because the inventory is exactly that: overstock, open-box, and end-of-life SKUs.",
      "The Woot-Off is the signature event — a rapid-fire deal carousel where new items rotate every 30 minutes (or instantly when one sells out), marked by the flashing lights. Condition matters here: listings clearly grade 'New', 'Refurbished', or 'Open Box', and refurbished carries its own warranty terms worth reading.",
      "Amazon Prime members get free standard shipping on Woot — the membership link makes deals on heavier items actually work. Because everything is time-boxed, the deals we surface from Woot have the shortest half-life in our feed; when you see one worth grabbing, it usually means today.",
    ],
    tips: [
      "Woot deals expire daily — check early, the good SKUs don't wait for lunch.",
      "Refurbished grading is honest but read the warranty terms per item.",
      "Prime accounts ship free on Woot — link it before buying anything heavy.",
    ],
    faqs: [
      {
        q: "Is Woot owned by Amazon?",
        a: "Yes — Amazon bought Woot in 2010. It operates independently as a daily-deals site, and Prime members get free shipping on Woot orders.",
      },
      {
        q: "What is a Woot-Off?",
        a: "A rapid-fire deal event where new items rotate every ~30 minutes or when stock runs out — the site runs flashing lights to signal one is live.",
      },
      {
        q: "Are Woot items new or refurbished?",
        a: "Both — every listing is clearly labeled New, Refurbished, or Open Box. Refurbished items include their own warranty terms stated on the listing.",
      },
    ],
  },

  office_depot: {
    slug: "office-depot",
    name: "Office Depot",
    retailers: ["office_depot"],
    network: "none",
    programStatus: "none",
    category: "Office Supplies",
    tagline: "Weekly-ad markdowns and clearance on office tech and furniture.",
    about: [
      "Office Depot's discount pattern is weekly-ad-driven: new markdowns rotate in each Sunday covering office supplies, tech accessories, paper, and furniture. The clearance section online carries deeper cuts — 40-60% off discontinued tech and furniture — than any single store because it clears regional warehouse stock.",
      "The loyalty program pays 2% back in rewards on most purchases with periodic bonus categories, and members get access to exclusive pricing events. Furniture and seating see the biggest swings — clearance desks and chairs regularly drop below half of original retail.",
      "Tech items here run hot-and-cold: peripherals and accessories get genuinely aggressive markdowns while laptops and tablets usually match rather than beat big-box competitors. The deals below track actual price history, so you're seeing real drops rather than routine weekly repricing.",
    ],
    tips: [
      "Check the weekly ad cycle — new markdowns land Sundays.",
      "Clearance furniture is the hidden value: desks and chairs at 50%+ off are common.",
      "Rewards members get periodic exclusive pricing events worth timing around.",
    ],
    faqs: [
      {
        q: "Does Office Depot have coupons?",
        a: "Yes — regular percent-off and dollar-off coupons circulate for office supplies and furniture, usually excluding tech and doorbusters.",
      },
      {
        q: "When does Office Depot have sales?",
        a: "Weekly ad sales refresh every Sunday; biggest events are back-to-school (July-August) and Black Friday.",
      },
      {
        q: "Does Office Depot price match?",
        a: "They match identical in-stock items from major competitors including Amazon and Staples.",
      },
    ],
  },

  best_buy: {
    slug: "best-buy",
    name: "Best Buy",
    retailers: ["best_buy"],
    network: "none",
    programStatus: "none",
    category: "Electronics",
    tagline: "Deal of the Day, open-box steals, and member-early-access events.",
    about: [
      "Best Buy's deal surface is predictable in structure if not content. The Deal of the Day is a genuine daily markdown (usually one flagship item plus a handful of secondary ones). Open-box items — store returns graded by condition — run 10-20% below new with the same return policy and often full warranty coverage.",
      "My Best Buy members (free tier) get early access to major sales events, and the paid tiers add exclusive pricing plus longer return windows. Black Friday doorbusters go live for members days before the public window — that's when the good SKUs move. Price matching is available at checkout against identical items at major competitors including Amazon.",
      "Seasonal peaks: Black Friday week and the holiday season are the biggest, with January clearance on TVs post-CES announcement, back-to-college (August) on laptops and dorm gear, and Super Bowl-adjacent TV sales in January-February. The feed below tracks real markdowns against price history.",
    ],
    tips: [
      "Open-box 'Excellent' grade is nearly new at 10-20% off — same return window applies.",
      "Free My Best Buy membership unlocks early event access — the doorbusters sell out in the member window.",
      "January is TV season: post-CES clearance hits last year's models hard.",
    ],
    faqs: [
      {
        q: "Does Best Buy price match Amazon?",
        a: "Yes — identical in-stock items sold/shipped by Amazon are matched at checkout or within the return period.",
      },
      {
        q: "Are Best Buy open-box items reliable?",
        a: "Open-box items are graded by condition and carry the same return policy as new. 'Excellent' grade units are typically indistinguishable from new.",
      },
      {
        q: "When are Best Buy's biggest sales?",
        a: "Black Friday week is the peak, with January TV clearance, August back-to-college, and holiday-season daily deals as the secondary peaks.",
      },
    ],
  },

  samsclub: {
    slug: "samsclub",
    name: "Sam's Club",
    retailers: ["samsclub"],
    network: "impact",
    programStatus: "joinable",
    category: "Warehouse Club",
    tagline: "Instant Savings booklets and member-only pricing — the quiet Costco rival.",
    about: [
      "Sam's Club discounts through its monthly Instant Savings booklet — member-only markdowns applied automatically at checkout, no coupons to clip. New books drop roughly every month with a predictable rotation through appliances, electronics, tires, and seasonal categories. 'Shocking Values' are the shorter flash markdowns that appear between booklets.",
      "Membership tiers matter: Club (base) gets access pricing; Plus adds early shopping hours, free shipping on most online items, and pharmacy/optical perks. Early-morning Plus hours are genuinely useful during big events — doorbuster inventory moves before regular hours start.",
      "Scan & Go (phone checkout) is worth using not just for convenience — some app-only prices and gas discounts route through it. Online, SamsClub.com runs exclusive deals not mirrored in-club, especially on furniture and larger appliances.",
    ],
    tips: [
      "Instant Savings books rotate monthly — appliances and tires appear on a dependable cadence.",
      "Plus membership's early hours are the real perk during holiday doorbusters.",
      "SamsClub.com exclusive deals aren't in the club — check online even if you shop in person.",
    ],
    faqs: [
      {
        q: "Does Sam's Club take coupons?",
        a: "No — like Costco, discounts come through the monthly Instant Savings booklet applied automatically at checkout.",
      },
      {
        q: "What's the difference between Club and Plus membership?",
        a: "Plus adds early shopping hours, free shipping on most items, and extra pharmacy/optical discounts — worth it mainly for early access to big events.",
      },
      {
        q: "Can I shop Sam's Club online without membership?",
        a: "Most online items require membership, though select promotions occasionally open to non-members with a surcharge.",
      },
    ],
  },

  adorama: {
    slug: "adorama",
    name: "Adorama",
    retailers: ["adorama"],
    network: "impact",
    programStatus: "joinable",
    category: "Photo & Electronics",
    tagline: "Camera-store pricing with VIP rewards and legit deal-of-the-day drops.",
    about: [
      "Adorama is the New York camera-and-electronics institution — the other half of the B&H rivalry. The deal structure: a rotating deal-of-the-day section with real markdowns on photo, video, audio, and computing gear, plus bundle deals that package accessories at below-combined pricing. VIP360 (their rewards program) earns points on purchases and unlocks member pricing on select items.",
      "The used department is the hidden value — rated-condition used gear (E+ to X grades) at meaningful discounts with a 30-day return policy and store warranty on many items. For camera bodies and lenses especially, used-stock pricing moves fast when the next model launches.",
      "Adorama bundles frequently beat the sum of parts: camera body + lens + card + bag packages priced below buying separately. Flash sales around NAB, holiday season, and new-product announcements are the peak windows. Education discounts apply for verified students and educators on eligible lines.",
    ],
    tips: [
      "Bundles beat parts — check the kit pricing even when you only want the body.",
      "Used department grades are honest; E+ to X-rated gear is where the value is.",
      "New-model announcements push prior-gen prices down fast — that's the window.",
    ],
    faqs: [
      {
        q: "Is Adorama legit?",
        a: "Yes — an established NYC photo/electronics retailer since 1974, authorized dealer for major brands, with standard return terms.",
      },
      {
        q: "Does Adorama have a rewards program?",
        a: "VIP360 earns points on purchases and includes member-exclusive pricing and perks on eligible items.",
      },
      {
        q: "Does Adorama price match?",
        a: "They evaluate price-match requests on authorized-dealer identical items — ask before checkout rather than assuming.",
      },
    ],
  },

  newegg: {
    slug: "newegg",
    name: "Newegg",
    retailers: ["newegg"],
    network: "impact",
    programStatus: "joinable",
    category: "Electronics",
    tagline: "Shell Shockers, combo deals, and the deepest PC-component markdowns online.",
    about: [
      "Newegg is still the specialist for PC components and peripherals. Shell Shocker deals are daily flash markdowns — real ones, often 30-50% on components and accessories. Combo deals (CPU+motherboard, GPU+monitor) discount the pair below individual pricing, and promo codes rotate constantly on select SKUs.",
      "EggPoints (the free loyalty program) earns on purchases, and Newegg Premier adds expedited shipping plus returns perks. Watch marketplace sellers as on any platform — 'Shipped and sold by Newegg' is the safer default versus marketplace listings.",
      "Peak windows: Black Friday/Cyber Monday on components, and post-launch dips when new GPU/CPU generations push prior-gen pricing down. Memory and storage prices cycle with NAND/DRAM markets — tracking beats timing by feel, which is what the deal feed below is for.",
    ],
    tips: [
      "Shell Shockers rotate daily — component deals worth grabbing don't last to evening.",
      "Combo-ups on CPU+board or GPU+monitor beat separate buys more often than not.",
      "Prefer 'Sold by Newegg' over marketplace sellers for returns and warranty.",
    ],
    faqs: [
      {
        q: "Does Newegg have promo codes?",
        a: "Yes — per-product and category promo codes rotate constantly, alongside Shell Shocker flash prices that need no code.",
      },
      {
        q: "Is Newegg safe for marketplace purchases?",
        a: "Prefer 'Shipped and sold by Newegg' — marketplace sellers vary in reliability and return handling.",
      },
      {
        q: "When are PC parts cheapest on Newegg?",
        a: "Black Friday week is the deepest; new GPU/CPU launches also push prior-gen prices down quickly.",
      },
    ],
  },

  lenovo: {
    slug: "lenovo",
    name: "Lenovo",
    retailers: ["lenovo"],
    network: "impact",
    programStatus: "joinable",
    category: "Computers",
    tagline: "Weekly eCoupons and doorbusters — never pay Lenovo list price.",
    about: [
      "Lenovo list prices are a fiction — the real price is whatever the current eCoupon produces. Weekly rotating codes take 30-50% off ThinkPads, IdeaPads, and Legion gaming machines, with deeper doorbuster events around holidays. A laptop 'marked' $1,400 realistically sells for $700-900 most weeks.",
      "The coupon mechanics: codes apply at checkout and rotate weekly, with different codes for different product families. Doorbusters add instant savings on top in event windows. Lenovo Perks (free) earns points toward future purchases, and verified students/military/teachers get standing discount programs.",
      "Same-model variance matters: ThinkPad X1 Carbon pricing depends on config — RAM and soldered storage can't be upgraded later on many models, so the deal that's $100 cheaper but half the RAM is no deal. The feed below tracks actual markdowns across configurations.",
    ],
    tips: [
      "Never buy at list — a weekly eCoupon of 30-50% off is always live for some product family.",
      "RAM and storage are soldered on most models — buy the config you'll need in three years.",
      "Doorbusters stack on eCoupon pricing during events — that's the absolute floor.",
    ],
    faqs: [
      {
        q: "Why is Lenovo always 'on sale'?",
        a: "List prices are deliberately high — weekly eCoupons of 30-50% produce the real price. There's always a code running.",
      },
      {
        q: "Does Lenovo offer student discounts?",
        a: "Yes — verified students, teachers, and military get standing discount programs that stack with some promos.",
      },
      {
        q: "When are Lenovo's biggest sales?",
        a: "Black Friday/Cyber Monday and back-to-school are the peaks, with doorbuster events most major holidays.",
      },
    ],
  },

  samsung: {
    slug: "samsung",
    name: "Samsung",
    retailers: ["samsung"],
    network: "impact",
    programStatus: "joinable",
    category: "Electronics",
    tagline: "Trade-in stacking and member prices on phones, TVs, and appliances.",
    about: [
      "Samsung.com deals run on a different engine than retail stores: trade-in credits. The headline prices on flagship phones and tablets assume trading in an old device — the instant credit structure means a $1,200 phone lands at $500-700 with a qualifying trade. Read the fine print on which devices qualify and what condition grade each fetches.",
      "Weekly Deals rotate across TVs, appliances, monitors, and mobile — Samsung pushes its own direct-store pricing hardest because it owns the margin. Samsung Rewards adds points on every purchase. Standing discount programs cover students, educators, military, first responders, and corporate employees — verified once through the offers portal, worth real percentages on top of sales.",
      "Event peaks: pre-order windows for new flagships (February Unpacked, summer foldables) carry the strongest trade-in bonuses and free-storage upgrades; Black Friday deepens TV and appliance pricing to annual lows. Certified refurbished devices on the Samsung store carry a one-year warranty.",
    ],
    tips: [
      "Trade-in value is the swing factor — check what your device qualifies for before comparing the sticker.",
      "Pre-order windows carry the year's best phone deals: boosted trade-in + free storage upgrade.",
      "Verify student/military/corporate status once — the standing discount stacks with most sales.",
    ],
    faqs: [
      {
        q: "Does Samsung have promo codes?",
        a: "Occasionally — most discounts are instant savings, trade-in credits, or member pricing. Codes exist for select events but the trade-in system is the bigger lever.",
      },
      {
        q: "Is Samsung trade-in instant credit real?",
        a: "Yes — credit applies at checkout immediately, then you send the old device. If it fails condition check they charge back the difference, so grade honestly.",
      },
      {
        q: "When are Samsung phone deals best?",
        a: "Pre-order windows for new flagships offer boosted trade-in values and free upgrades — better than the phone's Black Friday price months later.",
      },
    ],
  },

  dell: {
    slug: "dell",
    name: "Dell",
    retailers: ["dell"],
    network: "impact",
    programStatus: "joinable",
    category: "Computers",
    tagline: "Stackable coupons, doorbusters, and an outlet store that undercuts refurb prices.",
    about: [
      "Dell pricing is code-driven like Lenovo's: list prices assume a coupon, so the real comparison is the post-code total. Doorbuster events add limited-quantity instant savings, and Dell Rewards members earn 3-6% back toward future purchases. Sale events hit constantly — but the deepest windows are Black Friday, President's Day, and back-to-school.",
      "The Dell Outlet is the under-covered value channel: refurbished and scratch-and-dent systems at meaningful discounts with the same warranty as new in many cases, plus outlet-exclusive coupon codes that stack. Stock rotates constantly, so outlet hunting rewards refresh-frequent checking.",
      "Config discipline matters as much as the discount: RAM/storage upgrade paths vary by model (XPS and Alienware increasingly soldered), and the cheapest config is sometimes under-spec for the price class. Compare the post-coupon price against spec-equivalent competitors, not just the percent off.",
    ],
    tips: [
      "List price is fiction — always shop with the current coupon applied at checkout.",
      "Dell Outlet + an outlet coupon undercuts refurb pricing elsewhere on business-class machines.",
      "Rewards members get early access to doorbusters — sign up before the big events.",
    ],
    faqs: [
      {
        q: "Does Dell have coupons?",
        a: "Constantly — percent-off and dollar-off codes for specific product families rotate weekly, plus doorbuster instant savings during events.",
      },
      {
        q: "Is Dell Outlet reliable?",
        a: "Dell Outlet sells refurbished/scratch-and-dent systems with warranty coverage similar to new in many cases — grading terms are on each listing.",
      },
      {
        q: "When are Dell's biggest sales?",
        a: "Black Friday, President's Day, back-to-school, and end-of-quarter pushes (March/June/September/December) reliably produce doorbusters.",
      },
    ],
  },

  eufy: {
    slug: "eufy",
    name: "eufy",
    retailers: ["eufy"],
    network: "impact",
    programStatus: "joined",
    category: "Smart Home",
    tagline: "Anker-family smart home gear with no-subscription pricing as the hook.",
    about: [
      "eufy is Anker's smart home brand — robot vacuums, security cameras, video doorbells, and smart locks. The brand's core pitch is no monthly fees: local storage cameras and doorbells where competitors charge subscriptions. That framing matters for deal math — a eufy camera at a modest discount often beats a cheaper competitor once you subtract the subscription cost over two years.",
      "Direct-store promotions are frequent: percentage-off codes (new-customer and seasonal), bundle discounts on multi-camera kits, and certified-refurbished sections that cut prices further with warranty. eufy's own site often undercuts its own Amazon listings during direct-sale events — checking both channels on the same product takes a minute and pays off regularly.",
      "Seasonal pattern: Black Friday and Prime-adjacent events produce the deepest cuts on flagship vacuums and camera kits; new-model launches push prior-gen prices down meaningfully. The deals below are verified live prices on eufy inventory — we run this program directly.",
    ],
    tips: [
      "Compare the no-subscription total over two years — eufy's fee-free model changes the math vs. Ring/Nest.",
      "Certified-refurbished gear carries warranty at a steep cut — worth it for cameras and doorbells.",
      "The brand's own site frequently undercuts its Amazon listings during direct sales.",
    ],
    faqs: [
      {
        q: "Is eufy the same as Anker?",
        a: "eufy is Anker Innovations' smart home brand — same parent company as the Anker charging/audio lines.",
      },
      {
        q: "Do eufy cameras need a subscription?",
        a: "No — that's the selling point. Most eufy security products store footage locally with no monthly fee, unlike Ring or Nest.",
      },
      {
        q: "When are eufy's biggest sales?",
        a: "Black Friday and Prime Day-adjacent events cut deepest on vacuum and camera kits.",
      },
    ],
  },

  bhphoto: {
    slug: "bhphoto",
    name: "B&H Photo",
    retailers: ["bhphoto", "b&h", "bh_photo"],
    network: "none",
    programStatus: "none",
    category: "Photo & Electronics",
    tagline: "DealZone drops and EDU discounts from the photo industry's other giant.",
    about: [
      "B&H Photo is the New York camera institution — half a century of photo, video, audio, and pro electronics. The DealZone is the daily-deal page: real markdowns rotating every 24 hours on lenses, bodies, storage, lighting, and accessories, sometimes 40%+ off. DealZone items move on stock, not the clock — popular items sell out before the day ends.",
      "B&H's standing programs matter more than its sales: EDU Advantage (free for verified students/educators) unlocks real discounts on major product lines year-round; the Payboo store card returns the sales-tax equivalent as a discount on eligible purchases — effectively tax-free shopping in most states.",
      "Used department grading (like Adorama's) is honest, ranging N to D ratings with warranty coverage on most items. B&H doesn't run big coupon culture — the DealZone, EDU program, Payboo savings, and used stock are the four real discount surfaces.",
    ],
    tips: [
      "DealZone refreshes daily — high-demand items sell out mid-day, not midnight.",
      "Students/educators: EDU Advantage is free and works year-round on real gear.",
      "Payboo returns the sales-tax equivalent — a silent ~8% off in most states on eligible items.",
    ],
    faqs: [
      {
        q: "Is B&H Photo legit?",
        a: "Yes — NYC institution since 1973, authorized dealer for every major photo/electronics brand, standard return terms.",
      },
      {
        q: "Does B&H have coupons?",
        a: "Not really — discounts come via the daily DealZone, EDU Advantage, Payboo tax-equivalent savings, and used-department pricing.",
      },
      {
        q: "What is B&H EDU Advantage?",
        a: "Free program for verified students and educators with real discounts on eligible gear year-round — worth joining before any big purchase.",
      },
    ],
  },

  stylevana: {
    slug: "stylevana",
    name: "Stylevana",
    retailers: ["stylevana"],
    network: "awin",
    programStatus: "joinable",
    category: "Beauty",
    tagline: "K-beauty at import prices — codes and clearance on authentic stock.",
    about: [
      "Stylevana is a Hong Kong-based retailer for Korean and Japanese beauty — skincare, makeup, and sunscreens at import prices that often undercut US retail significantly. The draw is authentic product at grey-market-avoiding prices with direct-from-brand sourcing claims.",
      "The discount structure is code-heavy: percent-off codes rotate constantly, vana-club points accrue on purchases, and sale events (anniversary, seasonal) push sitewide cuts. Shipping is the tradeoff — free above a threshold, but lead times run one to several weeks, so stock-up planning beats impulse buying.",
      "Watch for batch and expiry honesty: K-beauty has shelf-life concerns (especially sunscreens) — Stylevana generally maintains decent turnover but checking manufacturing-date stamps on arrival is smart practice. The deals below track real markdowns on their catalog.",
    ],
    tips: [
      "Combine sitewide codes with the sale section for the deepest effective discounts.",
      "Free-shipping threshold is worth hitting — group orders amortize the wait.",
      "Check manufacturing dates on arrival — skincare has real shelf-life.",
    ],
    faqs: [
      {
        q: "Is Stylevana authentic?",
        a: "Stylevana is an established HK-based retailer for K-beauty with direct-brand sourcing claims — a mainstream option for import skincare rather than a grey reseller.",
      },
      {
        q: "How long does Stylevana shipping take?",
        a: "One to several weeks to the US depending on the shipping tier — it's an import, so plan ahead rather than buying at the last minute.",
      },
      {
        q: "Does Stylevana have coupon codes?",
        a: "Yes — rotating sitewide percentage codes are a standing feature, stacking with sale-section markdowns.",
      },
    ],
  },

  nike: {
    slug: "nike",
    name: "Nike",
    retailers: ["nike"],
    network: "cj",
    programStatus: "joinable",
    category: "Athletic",
    tagline: "Member-only pricing, SNKRS drops, and end-of-season markdown events.",
    about: [
      "Nike's deal model is membership-first. Nike Membership (free) unlocks member pricing on select items, free shipping, and early access to sales and limited drops. There are no traditional promo codes in the usual sense — discounts come through the sale section, member-exclusive prices, and seasonal clearance events.",
      "The markdown cadence: end-of-season clearances hit hardest (winter/spring transitions), 'Extra % off sale' events appear a few times a year and apply to already-reduced items — that's where the deepest real prices land. SNKRS app drops are separate from deals entirely — hyped releases don't discount, they resell.",
      "Nike.com competes against its own retail partners — the same shoe often lives at a different price on Foot Locker or Dick's. For staples (Pegasus, Metcon, Air Force 1) checking Nike's sale section during extra-off events usually finds the floor. The deals below track detected markdowns on Nike inventory across channels.",
    ],
    tips: [
      "Join Nike Membership free — member pricing and early access beats waiting for codes that rarely exist.",
      "'Extra % off sale' events stack on reduced prices — that's the annual price floor on most staples.",
      "Same-shoe price varies across Nike.com and retail partners — always cross-check the sale section.",
    ],
    faqs: [
      {
        q: "Does Nike have promo codes?",
        a: "Rarely — Nike discounts via its sale section, member pricing, and occasional 'extra % off sale' events rather than promo codes.",
      },
      {
        q: "When does Nike have sales?",
        a: "End-of-season clearances plus extra-off events a few times a year; Black Friday week is the biggest single window.",
      },
      {
        q: "Is Nike Membership free?",
        a: "Yes — free to join, unlocks member pricing, free shipping, and early access to drops and sales.",
      },
    ],
  },

  adidas: {
    slug: "adidas",
    name: "adidas",
    retailers: ["adidas"],
    network: "impact",
    programStatus: "joinable",
    category: "Athletic",
    tagline: "adiClub early access and outlet markdowns on three-stripe staples.",
    about: [
      "adidas discounts through adiClub — the free membership program that unlocks member pricing, early sale access, and point-earning on purchases. The sale section is substantial and rotates weekly; 'extra % off' codes on already-reduced items appear regularly during event windows.",
      "Outlet-quality markdowns online: adidas runs a dedicated outlet/clearance section where last season's colorways and training staples drop 40-60%. Premium collabs and current-season staples (Samba, Ultraboost flagships) rarely discount deep — the deals concentrate in lifestyle and older performance lines.",
      "Timing: Black Friday and end-of-season transitions are the anchors; mid-season 'spend-and-save' events fill gaps. As with Nike, adidas competes against its own retail channel — the same shoe may sit lower at Foot Locker or Amazon, so the markdown tracking below is the honest way to catch real cuts versus list.",
    ],
    tips: [
      "adiClub is free — join before browsing; member pricing applies automatically at checkout.",
      "Extra-off-sale codes during events produce the real floor prices on staples.",
      "Collabs and current-season icons rarely discount — focus deal hunting on lifestyle/older performance lines.",
    ],
    faqs: [
      {
        q: "Does adidas have promo codes?",
        a: "Periodically — extra-percent-off-sale codes appear during event windows, applying to already-reduced items for the deepest effective cuts.",
      },
      {
        q: "What is adidas adiClub?",
        a: "The free membership program — member pricing, early sale access, and points on every purchase.",
      },
      {
        q: "When does adidas have its biggest sales?",
        a: "Black Friday and end-of-season clearances are the anchors, with mid-season spend-and-save events between them.",
      },
    ],
  },
};

/** All mapped slugs — for sitemap + index generation. */
export const MERCHANT_SLUGS = Object.keys(MERCHANTS);

export function getMerchant(slug: string): Merchant | undefined {
  return MERCHANTS[slug];
}

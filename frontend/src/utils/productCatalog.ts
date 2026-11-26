import type { Product, ProductRecommendation } from '../types';
import logisticsWarehouseImg from '../assets/prod_logistics_warehouse.jpg';
import workforceImg from '../assets/cat_workforce.jpg';
import manufacturingImg from '../assets/cat_manufacturing.jpg';
import maintenanceImg from '../assets/cat_maintenance.jpg';
import procurementImg from '../assets/prod_enterprise_desk.jpg';
import visionAiImg from '../assets/cat_industrial_ai.jpg';

const SLUG_IMAGE_MAP: Record<string, string> = {
  'cal-logistics': logisticsWarehouseImg,
  calems: workforceImg,
  caltims: manufacturingImg,
  calbuy: procurementImg,
  'ai-beauty-consultant': visionAiImg,
  calcart: procurementImg,
  calrims: workforceImg,
  'asset-management': maintenanceImg,
  'cal-asset-management': maintenanceImg,
  calasset: maintenanceImg,
  'tvs-ped-portal': maintenanceImg,
  'tvs-ped': maintenanceImg,
  tvsped: maintenanceImg,
};

const PRODUCT_WEBSITE_URL_MAP: Record<string, string> = {
  'cal-logistics': 'https://caldimproducts.com/products/callogistic',
  callogistics: 'https://caldimproducts.com/products/callogistic',
  callogistic: 'https://caldimproducts.com/products/callogistic',
  calrims: 'https://caldimproducts.com/products/calrims',
  caltims: 'https://caldimproducts.com/products/caltims',
  calbuy: 'https://caldimproducts.com/products/calbuy',
  calems: 'https://caldimproducts.com/products/calems',
  calcart: 'https://caldimproducts.com/products/calcart',
  'ai-beauty-consultant': 'https://caldimproducts.com/products/ai-beauty-consultant',
  'asset-management': 'https://caldimproducts.com/products/assetmanagement',
  'cal-asset-management': 'https://caldimproducts.com/products/assetmanagement',
  assetmanagement: 'https://caldimproducts.com/products/assetmanagement',
  calasset: 'https://caldimproducts.com/products/assetmanagement',
  'tvs-ped-portal': 'https://caldimproducts.com/products/assetmanagement',
  'tvs-ped': 'https://caldimproducts.com/products/assetmanagement',
  tvsped: 'https://caldimproducts.com/products/assetmanagement',
};

function normalizeKey(value: string): string {
  return value.toLowerCase().replace(/[^a-z0-9]/g, '');
}

/**
 * Resolves the verified external product page URL (e.g., https://caldimproducts.com/products/callogistic).
 */
export function resolveProductWebsiteUrl(
  product?: Product,
  recommendationName?: string
): string | undefined {
  if (product?.slug) {
    const rawSlug = product.slug.toLowerCase().trim();
    const normSlug = normalizeKey(product.slug);
    if (PRODUCT_WEBSITE_URL_MAP[rawSlug]) return PRODUCT_WEBSITE_URL_MAP[rawSlug];
    if (PRODUCT_WEBSITE_URL_MAP[normSlug]) return PRODUCT_WEBSITE_URL_MAP[normSlug];
  }

  const nameKey = normalizeKey(product?.name || recommendationName || '');
  if (nameKey.includes('logistic') || nameKey.includes('wms') || nameKey.includes('tms')) {
    return 'https://caldimproducts.com/products/callogistic';
  }
  if (nameKey.includes('rims') || nameKey.includes('recruit') || nameKey.includes('talent')) {
    return 'https://caldimproducts.com/products/calrims';
  }
  if (nameKey.includes('tims')) {
    return 'https://caldimproducts.com/products/caltims';
  }
  if (nameKey.includes('buy')) {
    return 'https://caldimproducts.com/products/calbuy';
  }
  if (nameKey.includes('ems')) {
    return 'https://caldimproducts.com/products/calems';
  }
  if (nameKey.includes('asset') || nameKey.includes('equipmentlifecycle') || nameKey.includes('tvsped') || nameKey.includes('ped') || nameKey.includes('materialhandling') || nameKey.includes('plantengineering')) {
    return 'https://caldimproducts.com/products/assetmanagement';
  }

  return product?.website_url || undefined;
}

/**
 * Matches a backend ProductRecommendation against real products from /api/v1/products/
 * without inventing specs, prices, or unavailable catalog items.
 */
export function matchRecommendationToCatalogProduct(
  rec: ProductRecommendation,
  catalogProducts: Product[]
): Product | undefined {
  if (!catalogProducts || catalogProducts.length === 0) return undefined;

  if (rec.product_id) {
    const byId = catalogProducts.find((p) => p.id === rec.product_id);
    if (byId) return byId;
  }

  const recNorm = normalizeKey(rec.product_name || '');
  if (!recNorm) return undefined;

  // Exact or close substring match against slug or product name
  const exact = catalogProducts.find(
    (p) => normalizeKey(p.name) === recNorm || normalizeKey(p.slug) === recNorm
  );
  if (exact) return exact;

  const partial = catalogProducts.find((p) => {
    const pName = normalizeKey(p.name);
    const pSlug = normalizeKey(p.slug);
    return (
      recNorm.includes(pSlug) ||
      pName.includes(recNorm) ||
      recNorm.startsWith(pSlug) ||
      (pSlug === 'caltims' && recNorm.includes('caltims')) ||
      (pSlug === 'calems' && recNorm.includes('calems')) ||
      (pSlug === 'calbuy' && recNorm.includes('calbuy')) ||
      (pSlug === 'callogistics' && recNorm.includes('logistics')) ||
      (pSlug === 'aibeautyconsultant' && (recNorm.includes('beauty') || recNorm.includes('consultant'))) ||
      (pSlug === 'calcart' && (recNorm.includes('cart') || recNorm.includes('commerce'))) ||
      (pSlug === 'calrims' && (recNorm.includes('rims') || recNorm.includes('recruit') || recNorm.includes('talent'))) ||
      (pSlug.includes('asset') && (recNorm.includes('asset') || recNorm.includes('equipment') || recNorm.includes('ped') || recNorm.includes('tvsped') || recNorm.includes('materialhandling'))) ||
      (pSlug.includes('tvsped') && (recNorm.includes('asset') || recNorm.includes('tvsped') || recNorm.includes('ped') || recNorm.includes('materialhandling') || recNorm.includes('plantengineering'))) ||
      (pSlug.includes('ped') && (recNorm.includes('ped') || recNorm.includes('asset') || recNorm.includes('tvsped') || recNorm.includes('materialhandling')))
    );
  });

  return partial;
}

/**
 * Resolves the clean industrial photograph associated with a matched catalog product or category.
 * Returns null if no verified media or bundled category visual matches, allowing graceful SVG fallback.
 */
export function resolveProductPhoto(product?: Product, recommendationName?: string): string | null {
  if (product) {
    const approvedUrl = product.media?.find(
      (m) => m.is_approved && m.media_type === 'image' && /^https?:\/\//i.test(m.url)
    )?.url;
    if (approvedUrl) return approvedUrl;

    if (SLUG_IMAGE_MAP[product.slug]) {
      return SLUG_IMAGE_MAP[product.slug];
    }

    const catLower = (product.category || '').toLowerCase();
    if (catLower.includes('logistics') || catLower.includes('supply')) return logisticsWarehouseImg;
    if (catLower.includes('workforce') || catLower.includes('human')) return workforceImg;
    if (catLower.includes('procurement') || catLower.includes('vendor')) return procurementImg;
    if (catLower.includes('vision') || catLower.includes('ai')) return visionAiImg;
    if (catLower.includes('manufacturing')) return manufacturingImg;
  }

  if (recommendationName) {
    const key = normalizeKey(recommendationName);
    if (key.includes('logistics') || key.includes('wms') || key.includes('tms')) return logisticsWarehouseImg;
    if (key.includes('calems') || key.includes('workforce')) return workforceImg;
    if (key.includes('caltims') || key.includes('tool')) return manufacturingImg;
    if (key.includes('calbuy') || key.includes('procurement')) return procurementImg;
    if (key.includes('vision') || key.includes('beauty')) return visionAiImg;
    if (key.includes('asset') || key.includes('maintenance') || key.includes('ped') || key.includes('materialhandling') || key.includes('tvsped') || key.includes('tvs')) return maintenanceImg;
  }

  return null;
}

/**
 * Extracts verified, concise Key Benefits solely from real recommendation evidence points
 * or matched catalog capability titles—never fabricated.
 */
export function extractSupportedKeyBenefits(
  recommendations: ProductRecommendation[],
  catalogProducts: Product[]
): string[] {
  const seen = new Set<string>();
  const benefits: string[] = [];

  for (const rec of recommendations) {
    for (const pt of rec.evidence_points || []) {
      const cleaned = pt.trim();
      if (cleaned && cleaned.length <= 68 && !seen.has(cleaned.toLowerCase())) {
        seen.add(cleaned.toLowerCase());
        benefits.push(cleaned);
        if (benefits.length >= 4) return benefits;
      }
    }
  }

  if (benefits.length === 0) {
    for (const rec of recommendations) {
      const match = matchRecommendationToCatalogProduct(rec, catalogProducts);
      for (const cap of match?.capabilities || []) {
        const cleaned = cap.name.trim();
        if (cleaned && !seen.has(cleaned.toLowerCase())) {
          seen.add(cleaned.toLowerCase());
          benefits.push(cleaned);
          if (benefits.length >= 4) return benefits;
        }
      }
    }
  }

  return benefits;
}


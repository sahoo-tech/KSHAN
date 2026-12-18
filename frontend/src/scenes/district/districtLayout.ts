export interface DistrictBuilding {
  id: string;
  name: string;
  functionLabel: string;
  roleLabel: string;
  route: string;
  description: string;
  modelUrl: string;
  position: [number, number, number];
  rotationY: number;
  scale: number;
  accentColor: string;
  footprint: [number, number];
}

export const DISTRICT_BUILDINGS: DistrictBuilding[] = [
  {
    id: 'kirana-annapurna',
    name: 'Annapurna Kirana',
    functionLabel: 'Retail Storefront',
    roleLabel: 'Shopkeeper OS',
    route: '/shop',
    description:
      'Neighbourhood grocery & daily staples. Live shared baskets, voice/camera resolution, and two-party transaction attestation.',
    modelUrl: '/models/kirana_shop.glb',
    position: [-6.4, 0, 3.0],
    rotationY: Math.PI,
    scale: 1,
    accentColor: '#C56C45',
    footprint: [4.4, 3.8],
  },
  {
    id: 'clothing-atelier',
    name: 'Vastram Apparel',
    functionLabel: 'Customer Storefront',
    roleLabel: 'Customer Experience',
    route: '/customer',
    description:
      'Neighbourhood apparel showroom. Browse real-time inventory, build a shared basket with the store, and track doorstep delivery.',
    modelUrl: '/models/clothing_store.glb',
    position: [-1.4, 0, 3.1],
    rotationY: Math.PI,
    scale: 1,
    accentColor: '#526B91',
    footprint: [4.2, 4.0],
  },
  {
    id: 'electronics-bay',
    name: 'Circuit & Volt',
    functionLabel: 'Electronics & Appliances',
    roleLabel: 'Discover Shops',
    route: '/customer/discover',
    description:
      'Serial-tracked consumer electronics with verified receipts, split UPI + store credit payments, and condition-inspected returns.',
    modelUrl: '/models/electronics_store.glb',
    position: [3.8, 0, 3.0],
    rotationY: Math.PI,
    scale: 1,
    accentColor: '#526B91',
    footprint: [4.4, 3.8],
  },
  {
    id: 'hardware-works',
    name: 'Lohar Hardware',
    functionLabel: 'Tools & Materials',
    roleLabel: 'Inventory Engine',
    route: '/shop/inventory',
    description:
      'Loose-unit and bulk hardware stock governed by event-sourced inventory ledgers and physical cycle-count confidence scoring.',
    modelUrl: '/models/hardware_store.glb',
    position: [-6.4, 0, -2.8],
    rotationY: 0,
    scale: 1,
    accentColor: '#C56C45',
    footprint: [4.6, 4.0],
  },
  {
    id: 'stationery-press',
    name: 'Kagaz Stationery',
    functionLabel: 'Books & Office Supply',
    roleLabel: 'Shared Basket',
    route: '/customer/cart',
    description:
      'Neighbourhood stationery & print counter with multi-unit conversions, aliases, and instant customer-shopkeeper checkout.',
    modelUrl: '/models/stationery_shop.glb',
    position: [3.8, 0, -2.8],
    rotationY: 0,
    scale: 1,
    accentColor: '#89947D',
    footprint: [4.0, 3.6],
  },
  {
    id: 'warehouse-central',
    name: 'District Warehouse',
    functionLabel: 'Procurement & Storage',
    roleLabel: 'Procurement Hub',
    route: '/shop/procurement',
    description:
      'Central stock buffer linking wholesale purchase orders, invoice OCR verification, and discrepancy-guarded goods receiving.',
    modelUrl: '/models/warehouse.glb',
    position: [-2.0, 0, -8.8],
    rotationY: Math.PI,
    scale: 1,
    accentColor: '#89947D',
    footprint: [7.6, 5.6],
  },
  {
    id: 'supplier-metro',
    name: 'Metro Distribution',
    functionLabel: 'Supplier Facility',
    roleLabel: 'Supplier Workspace',
    route: '/supplier',
    description:
      'Wholesale supplier hub managing purchase order acceptance, 11-state shipment dispatches, and electronic/PDF invoice reconciliation.',
    modelUrl: '/models/supplier_facility.glb',
    position: [6.8, 0, -8.4],
    rotationY: Math.PI - 0.25,
    scale: 1,
    accentColor: '#526B91',
    footprint: [6.6, 5.0],
  },
  {
    id: 'delivery-hub',
    name: 'KSHAN Dispatch Hub',
    functionLabel: 'Logistics & Routing',
    roleLabel: 'Delivery Agent OS',
    route: '/delivery',
    description:
      'Two-wheeler and van dispatch station running 2-opt multi-stop route optimization, active GPS breadcrumbs, and OTP handover.',
    modelUrl: '/models/delivery_hub.glb',
    position: [8.6, 0, 0.4],
    rotationY: -Math.PI / 2,
    scale: 1,
    accentColor: '#C56C45',
    footprint: [5.2, 4.4],
  },
];

export interface CameraKeyframe {
  progress: number;
  position: [number, number, number];
  target: [number, number, number];
  label: string;
}

export const CAMERA_KEYFRAMES: CameraKeyframe[] = [
  {
    progress: 0.0,
    position: [15.5, 12.0, 17.5],
    target: [0.5, 0.8, -1.2],
    label: 'Architectural Overview',
  },
  {
    progress: 0.2,
    position: [9.5, 7.2, 12.5],
    target: [-0.8, 1.0, 1.2],
    label: 'District Scale',
  },
  {
    progress: 0.42,
    position: [-2.2, 4.8, 10.6],
    target: [-2.2, 1.1, 2.4],
    label: 'Retail Boulevard',
  },
  {
    progress: 0.62,
    position: [5.5, 7.6, -1.5],
    target: [2.2, 1.2, -7.2],
    label: 'Supply & Warehouse Bridge',
  },
  {
    progress: 0.82,
    position: [12.5, 5.8, 6.2],
    target: [3.2, 0.8, 1.2],
    label: 'Delivery Pathways',
  },
  {
    progress: 1.0,
    position: [-6.4, 3.2, 8.8],
    target: [-6.4, 1.2, 3.0],
    label: 'Storefront Threshold',
  },
];

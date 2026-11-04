import React from 'react';

export const IndustrialFacilityDiagram: React.FC = () => {
  return (
    <div className="relative w-full max-w-[620px] aspect-[16/11] select-none">
      <svg
        viewBox="0 0 680 460"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="w-full h-full drop-shadow-sm"
      >
        {/* Background Grid Lines / Floor Plane */}
        <path
          d="M60 380 L340 450 L640 330 L360 260 Z"
          fill="#F5F6F4"
          stroke="#E2E7E4"
          strokeWidth="1.5"
          strokeDasharray="4 4"
        />

        {/* Factory Building (Left / Background) */}
        <g stroke="#262E2B" strokeWidth="1.75" strokeLinejoin="round" strokeLinecap="round">
          {/* Twin Chimneys */}
          <path d="M425 90 L425 155 M435 90 L435 155 M423 90 L437 90" fill="#EAEFED" />
          <path d="M450 100 L450 165 M460 100 L460 165 M448 100 L462 100" fill="#EAEFED" />
          
          {/* Factory Sawtooth Roof & Walls */}
          <path d="M390 180 L420 145 L420 170 L450 135 L450 160 L480 125 L500 135 L500 205 L390 245 Z" fill="#FFFFFF" />
          <path d="M390 180 L330 202 L330 270 L390 245 Z" fill="#F0F3F1" />
          {/* Small Factory Windows */}
          <path d="M345 220 L370 210 L370 225 L345 235 Z" fill="#DDE4E1" />
          <path d="M345 240 L370 230 L370 245 L345 255 Z" fill="#DDE4E1" />
        </g>

        {/* Robotic Pick & Place Arm (Left Forecourt) */}
        <g stroke="#126D65" strokeWidth="1.5" strokeLinejoin="round">
          <circle cx="360" cy="300" r="8" fill="#E8F2F0" />
          <path d="M360 292 L360 275 L375 260 L385 270" fill="none" strokeWidth="2" />
          <path d="M385 270 L380 275 M385 270 L390 275" />
          <rect x="375" y="278" width="16" height="12" fill="#E8F2F0" stroke="#262E2B" strokeWidth="1.25" />
        </g>

        {/* Inbound Pallet Stacks */}
        <g stroke="#262E2B" strokeWidth="1.25" fill="#FFFFFF">
          <path d="M365 320 L385 312 L400 318 L380 326 Z" fill="#EAEFED" />
          <path d="M365 320 L365 328 L380 334 L380 326 Z" fill="#DDE4E1" />
          <path d="M380 326 L380 334 L400 326 L400 318 Z" fill="#F0F3F1" />
        </g>

        {/* Main Warehouse Complex (Isometric Cutaway Structure) */}
        <g stroke="#262E2B" strokeWidth="1.75" strokeLinejoin="round" strokeLinecap="round">
          {/* Main Roof Slab */}
          <path d="M380 240 L540 180 L650 225 L490 285 Z" fill="#FFFFFF" />
          <path d="M380 240 L380 246 L490 291 L490 285 Z" fill="#D2DBD6" />
          <path d="M490 285 L490 291 L650 231 L650 225 Z" fill="#BCC8C2" />

          {/* Left Cutaway Interior (High-Bay Pallet Racking) */}
          <path d="M380 246 L485 288 L485 375 L380 335 Z" fill="#F7FAF8" />
          
          {/* Steel Racks Inside Warehouse */}
          <g stroke="#68716D" strokeWidth="1.2" strokeLinecap="round">
            <line x1="400" y1="262" x2="400" y2="340" />
            <line x1="425" y1="272" x2="425" y2="350" />
            <line x1="450" y1="282" x2="450" y2="360" />
            <line x1="475" y1="292" x2="475" y2="370" />

            {/* Shelf Beams */}
            <line x1="395" y1="285" x2="480" y2="320" />
            <line x1="395" y1="310" x2="480" y2="345" />

            {/* Pallet Bins on Shelves */}
            <rect x="405" y="278" width="14" height="10" fill="#E8F2F0" stroke="#126D65" strokeWidth="1" />
            <rect x="430" y="288" width="14" height="10" fill="#FFFFFF" stroke="#262E2B" strokeWidth="1" />
            <rect x="455" y="298" width="14" height="10" fill="#EAEFED" stroke="#262E2B" strokeWidth="1" />
            <rect x="405" y="303" width="14" height="10" fill="#FFFFFF" stroke="#262E2B" strokeWidth="1" />
            <rect x="430" y="313" width="14" height="10" fill="#E8F2F0" stroke="#126D65" strokeWidth="1" />
            <rect x="455" y="323" width="14" height="10" fill="#FFFFFF" stroke="#262E2B" strokeWidth="1" />
          </g>

          {/* Warehouse Right Facade (Loading Docks) */}
          <path d="M485 288 L645 228 L645 315 L485 375 Z" fill="#FFFFFF" />

          {/* Roll-up Dock Doors */}
          <path d="M515 295 L560 278 L560 355 L515 372 Z" fill="#F0F4F2" stroke="#68716D" strokeWidth="1.2" />
          <line x1="515" y1="310" x2="560" y2="293" stroke="#CBD5D0" strokeWidth="1" />
          <line x1="515" y1="325" x2="560" y2="308" stroke="#CBD5D0" strokeWidth="1" />
          <line x1="515" y1="340" x2="560" y2="323" stroke="#CBD5D0" strokeWidth="1" />
          <line x1="515" y1="355" x2="560" y2="338" stroke="#CBD5D0" strokeWidth="1" />

          <path d="M580 270 L625 253 L625 330 L580 347 Z" fill="#E8F2F0" stroke="#126D65" strokeWidth="1.2" />
          <line x1="580" y1="285" x2="625" y2="268" stroke="#CBD5D0" strokeWidth="1" />
          <line x1="580" y1="300" x2="625" y2="283" stroke="#CBD5D0" strokeWidth="1" />
          <line x1="580" y1="315" x2="625" y2="298" stroke="#CBD5D0" strokeWidth="1" />
        </g>

        {/* Industrial Forklift (Foreground Center) */}
        <g stroke="#262E2B" strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round">
          {/* Wheels */}
          <circle cx="445" cy="375" r="7" fill="#191D1B" />
          <circle cx="475" cy="387" r="7" fill="#191D1B" />
          {/* Body */}
          <path d="M435 365 L460 365 L475 372 L485 372 L485 360 L460 352 L445 352 Z" fill="#126D65" stroke="#104E49" />
          {/* Roll Cage & Mast */}
          <path d="M445 352 L445 330 L460 330 L465 352" fill="none" />
          <line x1="475" y1="335" x2="475" y2="385" strokeWidth="2" stroke="#262E2B" />
          {/* Fork Carriage & Pallet */}
          <path d="M475 365 L490 370 M475 375 L490 380" strokeWidth="2" />
          <rect x="480" y="358" width="16" height="12" fill="#FFFFFF" stroke="#262E2B" strokeWidth="1.25" />
        </g>

        {/* Logistics Semi-Truck / Fleet Delivery (Right Dock) */}
        <g stroke="#262E2B" strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round">
          {/* Wheels */}
          <circle cx="620" cy="328" r="6" fill="#191D1B" />
          <circle cx="634" cy="323" r="6" fill="#191D1B" />
          <circle cx="658" cy="314" r="6" fill="#191D1B" />
          {/* Trailer Cargo Box */}
          <path d="M605 260 L645 245 L645 315 L605 330 Z" fill="#FFFFFF" />
          {/* Truck Cab */}
          <path d="M645 275 L665 268 L670 295 L665 310 L645 315 Z" fill="#F0F4F2" />
          <path d="M648 277 L660 273 L663 290 L648 295 Z" fill="#DDE4E1" />
        </g>

        {/* Mounted Digital Twin Dashboard Screen (Roof of Warehouse) */}
        <g stroke="#191D1B" strokeWidth="1.5" strokeLinejoin="round">
          {/* Screen Stand */}
          <line x1="510" y1="210" x2="510" y2="185" strokeWidth="2" />
          <line x1="570" y1="187" x2="570" y2="162" strokeWidth="2" />

          {/* Screen Bezel */}
          <path d="M485 145 L595 105 L595 195 L485 235 Z" fill="#FFFFFF" stroke="#126D65" strokeWidth="2" />

          {/* Dashboard Header Bar */}
          <path d="M488 152 L592 114" stroke="#DDE2DE" strokeWidth="1" />

          {/* Chart Content Inside Screen */}
          {/* Bar Chart Series */}
          <g fill="#126D65" stroke="none">
            <rect x="495" y="195" width="6" height="24" rx="1" transform="skewY(-20)" />
            <rect x="506" y="185" width="6" height="34" rx="1" transform="skewY(-20)" />
            <rect x="517" y="172" width="6" height="47" rx="1" transform="skewY(-20)" />
            <rect x="528" y="165" width="6" height="54" rx="1" transform="skewY(-20)" />
            <rect x="539" y="152" width="6" height="67" rx="1" transform="skewY(-20)" />
          </g>

          {/* KPI Sparklines */}
          <path d="M500 162 L525 152 L550 156 L580 142" stroke="#237A52" strokeWidth="2" fill="none" />
          <circle cx="580" cy="142" r="3" fill="#237A52" />

          <path d="M555 175 L585 165" stroke="#68716D" strokeWidth="1.5" strokeDasharray="2 2" />
          <path d="M555 185 L585 175" stroke="#68716D" strokeWidth="1.5" />
        </g>

        {/* Floating Industrial Network Nodes (Connected via Dotted Callouts) */}
        {/* Node 1: Factory / Production */}
        <g transform="translate(360, 110)">
          <line x1="16" y1="32" x2="35" y2="60" stroke="#126D65" strokeWidth="1.25" strokeDasharray="3 3" />
          <rect x="0" y="0" width="34" height="34" rx="8" fill="#FFFFFF" stroke="#DDE2DE" strokeWidth="1.5" />
          <path d="M9 24 L9 18 L13 15 L17 18 L21 15 L25 18 L25 24 Z" stroke="#126D65" strokeWidth="1.5" fill="none" />
        </g>

        {/* Node 2: Workforce Operations */}
        <g transform="translate(470, 70)">
          <line x1="18" y1="34" x2="35" y2="65" stroke="#126D65" strokeWidth="1.25" strokeDasharray="3 3" />
          <rect x="0" y="0" width="36" height="36" rx="8" fill="#FFFFFF" stroke="#DDE2DE" strokeWidth="1.5" />
          {/* Users Icon */}
          <circle cx="18" cy="14" r="4" stroke="#126D65" strokeWidth="1.5" />
          <path d="M10 26 C10 22 14 21 18 21 C22 21 26 22 26 26" stroke="#126D65" strokeWidth="1.5" fill="none" />
        </g>

        {/* Node 3: Warehouse & Inventory Bins */}
        <g transform="translate(565, 80)">
          <line x1="18" y1="34" x2="25" y2="65" stroke="#126D65" strokeWidth="1.25" strokeDasharray="3 3" />
          <rect x="0" y="0" width="36" height="36" rx="8" fill="#FFFFFF" stroke="#DDE2DE" strokeWidth="1.5" />
          {/* 3D Box Icon */}
          <path d="M18 10 L26 14 L18 18 L10 14 Z" stroke="#126D65" strokeWidth="1.5" fill="none" />
          <path d="M10 14 L10 23 L18 27 L26 23 L26 14" stroke="#126D65" strokeWidth="1.5" fill="none" />
          <line x1="18" y1="18" x2="18" y2="27" stroke="#126D65" strokeWidth="1.5" />
        </g>

        {/* Node 4: Fleet / Logistics GPS Location */}
        <g transform="translate(630, 120)">
          <line x1="16" y1="34" x2="10" y2="75" stroke="#126D65" strokeWidth="1.25" strokeDasharray="3 3" />
          <rect x="0" y="0" width="34" height="34" rx="8" fill="#FFFFFF" stroke="#DDE2DE" strokeWidth="1.5" />
          {/* Map Pin Icon */}
          <path d="M17 10 C14 10 12 12.2 12 15 C12 19 17 24 17 24 C17 24 22 19 22 15 C22 12.2 20 10 17 10 Z" stroke="#126D65" strokeWidth="1.5" fill="none" />
          <circle cx="17" cy="15" r="2" fill="#126D65" />
        </g>
      </svg>
    </div>
  );
};


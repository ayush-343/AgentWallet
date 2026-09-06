import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

def create_deck():
    prs = Presentation()
    # 16:9 Widescreen standard
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_slide_layout = prs.slide_layouts[6]

    # Color Palette
    BG_COLOR = RGBColor(11, 15, 25)          # Deep Navy/Charcoal #0B0F19
    CARD_BG = RGBColor(22, 30, 48)           # Slate Navy Card #161E30
    CARD_BORDER = RGBColor(37, 53, 80)       # Card Border #253550
    CARD_BG_LIGHT = RGBColor(28, 38, 59)     # Slightly lighter card
    
    TEXT_WHITE = RGBColor(248, 250, 252)     # #F8FAFC
    TEXT_MUTED = RGBColor(148, 163, 184)     # #94A3B8
    TEXT_DIM = RGBColor(100, 116, 139)       # #64748B
    
    ACCENT_BLUE = RGBColor(14, 130, 252)     # Razorpay Blue #0E82FC
    ACCENT_CYAN = RGBColor(56, 189, 248)     # Bright Cyan #38BDF8
    ACCENT_GREEN = RGBColor(16, 185, 129)    # Emerald Success #10B981
    ACCENT_AMBER = RGBColor(245, 158, 11)    # Amber Warning #F59E0B
    ACCENT_RED = RGBColor(239, 68, 68)       # Crimson Error #EF4444

    def add_bg(slide):
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
        bg.fill.solid()
        bg.fill.fore_color.rgb = BG_COLOR
        bg.line.fill.background()
        return bg

    def add_header(slide, tag, title, subtitle=None):
        # Category Tag / Badge
        tag_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.45), Inches(11.7), Inches(0.35))
        tf_tag = tag_box.text_frame
        tf_tag.word_wrap = True
        tf_tag.margin_left = tf_tag.margin_top = tf_tag.margin_right = tf_tag.margin_bottom = 0
        p_tag = tf_tag.paragraphs[0]
        p_tag.text = tag.upper()
        p_tag.font.size = Pt(11)
        p_tag.font.bold = True
        p_tag.font.color.rgb = ACCENT_CYAN
        
        # Main Title
        title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.75), Inches(11.7), Inches(0.65))
        tf_title = title_box.text_frame
        tf_title.word_wrap = True
        tf_title.margin_left = tf_title.margin_top = tf_title.margin_right = tf_title.margin_bottom = 0
        p_title = tf_title.paragraphs[0]
        p_title.text = title
        p_title.font.size = Pt(26)
        p_title.font.bold = True
        p_title.font.color.rgb = TEXT_WHITE
        
        # Subtitle if present
        if subtitle:
            sub_box = slide.shapes.add_textbox(Inches(0.8), Inches(1.35), Inches(11.7), Inches(0.4))
            tf_sub = sub_box.text_frame
            tf_sub.word_wrap = True
            tf_sub.margin_left = tf_sub.margin_top = tf_sub.margin_right = tf_sub.margin_bottom = 0
            p_sub = tf_sub.paragraphs[0]
            p_sub.text = subtitle
            p_sub.font.size = Pt(13)
            p_sub.font.color.rgb = TEXT_MUTED

    def add_card(slide, left, top, width, height, bg_col=CARD_BG, border_col=CARD_BORDER):
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
        card.fill.solid()
        card.fill.fore_color.rgb = bg_col
        card.line.color.rgb = border_col
        card.line.width = Pt(1.2)
        return card

    def add_notes(slide, notes_text):
        notes = slide.notes_slide
        tf = notes.notes_text_frame
        tf.text = notes_text

    # =========================================================================
    # SLIDE 1: Title Slide
    # =========================================================================
    s1 = prs.slides.add_slide(blank_slide_layout)
    add_bg(s1)

    # Accent decorative banner card
    dec = add_card(s1, Inches(0.8), Inches(1.1), Inches(11.733), Inches(5.3), bg_col=CARD_BG, border_col=CARD_BORDER)
    
    # Track Pill
    pill = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.4), Inches(1.6), Inches(4.8), Inches(0.45))
    pill.fill.solid()
    pill.fill.fore_color.rgb = CARD_BG_LIGHT
    pill.line.color.rgb = ACCENT_BLUE
    pill.line.width = Pt(1)
    tf_pill = pill.text_frame
    tf_pill.vertical_anchor = MSO_ANCHOR.MIDDLE
    p_pill = tf_pill.paragraphs[0]
    p_pill.text = "⚡ RAZORPAY AI BUILDATHON 2026 | TRACK 01"
    p_pill.font.size = Pt(11)
    p_pill.font.bold = True
    p_pill.font.color.rgb = ACCENT_CYAN
    p_pill.alignment = PP_ALIGN.CENTER

    # Project Title
    t_box = s1.shapes.add_textbox(Inches(1.4), Inches(2.2), Inches(10.5), Inches(1.2))
    tf_t = t_box.text_frame
    tf_t.word_wrap = True
    p_t = tf_t.paragraphs[0]
    p_t.text = "AgentWallet"
    p_t.font.size = Pt(50)
    p_t.font.bold = True
    p_t.font.color.rgb = TEXT_WHITE
    
    # Subtitle
    sub_box = s1.shapes.add_textbox(Inches(1.4), Inches(3.45), Inches(10.5), Inches(0.8))
    tf_sub = sub_box.text_frame
    tf_sub.word_wrap = True
    p_sub = tf_sub.paragraphs[0]
    p_sub.text = "Zero-Trust Financial Control Plane for Autonomous Agentic Commerce"
    p_sub.font.size = Pt(20)
    p_sub.font.color.rgb = ACCENT_CYAN

    # One line hook
    hook_box = s1.shapes.add_textbox(Inches(1.4), Inches(4.25), Inches(10.5), Inches(0.9))
    tf_hook = hook_box.text_frame
    tf_hook.word_wrap = True
    p_hook = tf_hook.paragraphs[0]
    p_hook.text = "Giving AI agents purpose-bound spending authority — not credentials.\nEvery money action explainable, bounded, gated, and natively settled on Razorpay."
    p_hook.font.size = Pt(14)
    p_hook.font.color.rgb = TEXT_MUTED

    # Bottom Meta Bar
    meta_box = s1.shapes.add_textbox(Inches(1.4), Inches(5.4), Inches(10.5), Inches(0.6))
    tf_meta = meta_box.text_frame
    p_meta = tf_meta.paragraphs[0]
    p_meta.text = "Track 01: AI Growth & Agentic Commerce  •  Full Stack Live Demo  •  Razorpay Standard Checkout"
    p_meta.font.size = Pt(12)
    p_meta.font.color.rgb = TEXT_DIM

    add_notes(s1, (
        "Script (Scene 1 Hook):\n"
        "When an AI agent needs to buy something — spin up a cloud server, order supplies, procure API credits — "
        "what happens today? You either give it your credit card, which is terrifying, or put a human in front of every single transaction, "
        "which kills the entire point of automation. This is AgentWallet: a zero-trust financial control plane for agentic commerce, "
        "built natively on top of Razorpay."
    ))

    # =========================================================================
    # SLIDE 2: The Problem
    # =========================================================================
    s2 = prs.slides.add_slide(blank_slide_layout)
    add_bg(s2)
    add_header(s2, "The Core Dilemma", "Why Agentic Commerce Breaks Traditional Payments", 
               "Autonomous agents need to purchase goods and services, but current financial rails offer only two bad extremes.")

    col_w = Inches(3.64)
    h = Inches(4.9)
    top = Inches(1.9)

    # Card 1: The Credit Card Trap
    add_card(s2, Inches(0.8), top, col_w, h, border_col=ACCENT_RED)
    c1_box = s2.shapes.add_textbox(Inches(1.0), top + Inches(0.2), col_w - Inches(0.4), h - Inches(0.4))
    tf_c1 = c1_box.text_frame
    tf_c1.word_wrap = True
    p = tf_c1.paragraphs[0]
    p.text = "🚨 Dilemma A: Raw Credentials"
    p.font.size = Pt(17)
    p.font.bold = True
    p.font.color.rgb = ACCENT_RED
    
    points1 = [
        "Passing credit cards or API secret keys directly to LLM agents.",
        "Prompt injection vulnerability: malicious prompts can hijack payments.",
        "Runaway spending loops: hallucinating agents drain bank balances in minutes.",
        "Zero blast-radius containment or intent-bound restrictions."
    ]
    for pt in points1:
        p = tf_c1.add_paragraph()
        p.text = "• " + pt
        p.font.size = Pt(13)
        p.font.color.rgb = TEXT_MUTED
        p.space_before = Pt(10)

    # Card 2: The Human Bottleneck
    add_card(s2, Inches(4.84), top, col_w, h, border_col=ACCENT_AMBER)
    c2_box = s2.shapes.add_textbox(Inches(5.04), top + Inches(0.2), col_w - Inches(0.4), h - Inches(0.4))
    tf_c2 = c2_box.text_frame
    tf_c2.word_wrap = True
    p = tf_c2.paragraphs[0]
    p.text = "⏳ Dilemma B: 100% Human Approval"
    p.font.size = Pt(17)
    p.font.bold = True
    p.font.color.rgb = ACCENT_AMBER

    points2 = [
        "Requiring an admin or manager to click 'Approve' for every $5 or ₹100 item.",
        "Completely defeats the purpose of autonomous background workflows.",
        "Approval fatigue leads to rubber-stamping without real scrutiny.",
        "Massive latency delays autonomous agent tasks by hours or days."
    ]
    for pt in points2:
        p = tf_c2.add_paragraph()
        p.text = "• " + pt
        p.font.size = Pt(13)
        p.font.color.rgb = TEXT_MUTED
        p.space_before = Pt(10)

    # Card 3: The Missing Layer
    add_card(s2, Inches(8.88), top, col_w, h, border_col=ACCENT_GREEN)
    c3_box = s2.shapes.add_textbox(Inches(9.08), top + Inches(0.2), col_w - Inches(0.4), h - Inches(0.4))
    tf_c3 = c3_box.text_frame
    tf_c3.word_wrap = True
    p = tf_c3.paragraphs[0]
    p.text = "💡 The Missing Control Plane"
    p.font.size = Pt(17)
    p.font.bold = True
    p.font.color.rgb = ACCENT_GREEN

    points3 = [
        "Agents must possess purpose-bound spending authority — NOT credentials.",
        "Predictable, deterministic guardrails rather than probabilistic LLM trust.",
        "Micro-purchases auto-approve autonomously under strict velocity limits.",
        "High-value or anomalous purchases automatically escalate to humans."
    ]
    for pt in points3:
        p = tf_c3.add_paragraph()
        p.text = "• " + pt
        p.font.size = Pt(13)
        p.font.color.rgb = TEXT_MUTED
        p.space_before = Pt(10)

    add_notes(s2, (
        "Script (Scene 1 continued):\n"
        "AI agents are executing real-world procurement, but traditional payment gateways expect humans. "
        "Giving an agent a corporate credit card is an unacceptable security hazard. On the flip side, manually approving "
        "every single ₹500 cloud instance defeats autonomous agents. AgentWallet solves this paradox by introducing a zero-trust "
        "financial firewall between the AI agent and the payment rails."
    ))

    # =========================================================================
    # SLIDE 3: The Solution Philosophy
    # =========================================================================
    s3 = prs.slides.add_slide(blank_slide_layout)
    add_bg(s3)
    add_header(s3, "Core Philosophy", "The Agent Proposes — The Policy Engine Disposes", 
               "Separation of concerns: Probabilistic intelligence for procurement; Deterministic math for financial governance.")

    # Big Banner
    ban = add_card(s3, Inches(0.8), Inches(1.85), Inches(11.733), Inches(1.4), bg_col=CARD_BG_LIGHT, border_col=ACCENT_BLUE)
    ban_box = s3.shapes.add_textbox(Inches(1.1), Inches(2.0), Inches(11.1), Inches(1.1))
    tf_ban = ban_box.text_frame
    tf_ban.word_wrap = True
    p = tf_ban.paragraphs[0]
    p.text = "🔑 Fundamental Architectural Rule: Zero LLM in the Money Loop"
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = ACCENT_CYAN
    p2 = tf_ban.add_paragraph()
    p2.text = "AI Agents use LLMs to understand natural language intent, find vendors, and propose itemized purchases.\nHowever, the Approve / Deny / Escalate decision is 100% deterministic code. No prompt injection can override financial policy."
    p2.font.size = Pt(13)
    p2.font.color.rgb = TEXT_WHITE
    p2.space_before = Pt(6)

    # 3 Pillar Cards below
    p_w = Inches(3.64)
    p_top = Inches(3.5)
    p_h = Inches(3.3)

    # Pillar 1
    add_card(s3, Inches(0.8), p_top, p_w, p_h)
    p1_box = s3.shapes.add_textbox(Inches(1.0), p_top + Inches(0.2), p_w - Inches(0.4), p_h - Inches(0.4))
    tf1 = p1_box.text_frame
    tf1.word_wrap = True
    p = tf1.paragraphs[0]
    p.text = "🛡️ 1. Explainable & Bounded"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = TEXT_WHITE
    bullet_list1 = [
        "Category envelopes with hard budget ceilings (e.g., ₹15,000)",
        "Per-transaction caps (e.g., ₹1,000 auto-approval)",
        "Every decision accompanied by full rule execution tree"
    ]
    for b in bullet_list1:
        p = tf1.add_paragraph()
        p.text = "• " + b
        p.font.size = Pt(12)
        p.font.color.rgb = TEXT_MUTED
        p.space_before = Pt(8)

    # Pillar 2
    add_card(s3, Inches(4.84), p_top, p_w, p_h)
    p2_box = s3.shapes.add_textbox(Inches(5.04), p_top + Inches(0.2), p_w - Inches(0.4), p_h - Inches(0.4))
    tf2 = p2_box.text_frame
    tf2.word_wrap = True
    p = tf2.paragraphs[0]
    p.text = "⚖️ 2. Dynamic Gating"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = TEXT_WHITE
    bullet_list2 = [
        "Small routine purchases execute instantly with zero latency",
        "Threshold breaches halt automatically for human approval",
        "Tamper detection & blocked categories fail-closed instantly"
    ]
    for b in bullet_list2:
        p = tf2.add_paragraph()
        p.text = "• " + b
        p.font.size = Pt(12)
        p.font.color.rgb = TEXT_MUTED
        p.space_before = Pt(8)

    # Pillar 3
    add_card(s3, Inches(8.88), p_top, p_w, p_h)
    p3_box = s3.shapes.add_textbox(Inches(9.08), p_top + Inches(0.2), p_w - Inches(0.4), p_h - Inches(0.4))
    tf3 = p3_box.text_frame
    tf3.word_wrap = True
    p = tf3.paragraphs[0]
    p.text = "💳 3. Razorpay Native"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = TEXT_WHITE
    bullet_list3 = [
        "Zero credential exposure to agent or frontend client",
        "Server-side Orders API triggered only upon valid approval",
        "Cryptographic HMAC-SHA256 signature verification"
    ]
    for b in bullet_list3:
        p = tf3.add_paragraph()
        p.text = "• " + b
        p.font.size = Pt(12)
        p.font.color.rgb = TEXT_MUTED
        p.space_before = Pt(8)

    add_notes(s3, (
        "Script (Scene 1 conclusion):\n"
        "Here is the key design choice: AI agents drive procurement. They parse natural language intent, select catalog items, "
        "and reason about what to buy. But the financial decision — approve, deny, or escalate — that is NEVER left to LLM probability. "
        "It is a deterministic policy engine running hard-coded rules. The agent proposes, the engine disposes."
    ))

    # =========================================================================
    # SLIDE 4: Architecture Diagram & Technical Stack
    # =========================================================================
    s4 = prs.slides.add_slide(blank_slide_layout)
    add_bg(s4)
    add_header(s4, "System Architecture", "End-to-End Three-Tier Architecture", 
               "A secure pipeline separating agent intent from financial settlement.")

    # Image placement on Left
    img_path = "/Users/ayushsrivastava/Projects/Razorpay/architecture_diagram.jpg"
    if os.path.exists(img_path):
        # Add card backing for image
        add_card(s4, Inches(0.8), Inches(1.85), Inches(7.6), Inches(4.9))
        s4.shapes.add_picture(img_path, Inches(0.9), Inches(1.95), width=Inches(7.4), height=Inches(4.7))
    else:
        # Fallback card
        add_card(s4, Inches(0.8), Inches(1.85), Inches(7.6), Inches(4.9))

    # Right side 3 Layer Explanation Cards
    rx = Inches(8.65)
    rw = Inches(3.88)

    # Layer 1
    add_card(s4, rx, Inches(1.85), rw, Inches(1.5))
    l1_box = s4.shapes.add_textbox(rx + Inches(0.15), Inches(1.95), rw - Inches(0.3), Inches(1.3))
    tf_l1 = l1_box.text_frame
    tf_l1.word_wrap = True
    p = tf_l1.paragraphs[0]
    p.text = "1. Next.js Dashboard Layer"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = ACCENT_CYAN
    p = tf_l1.add_paragraph()
    p.text = "Agent procurement console, live budget envelopes, policy rule visualizer, and Razorpay Checkout.js modal integration."
    p.font.size = Pt(11)
    p.font.color.rgb = TEXT_MUTED

    # Layer 2
    add_card(s4, rx, Inches(3.55), rw, Inches(1.5))
    l2_box = s4.shapes.add_textbox(rx + Inches(0.15), Inches(3.65), rw - Inches(0.3), Inches(1.3))
    tf_l2 = l2_box.text_frame
    tf_l2.word_wrap = True
    p = tf_l2.paragraphs[0]
    p.text = "2. FastAPI Policy Engine"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = ACCENT_GREEN
    p = tf_l2.add_paragraph()
    p.text = "Pure deterministic evaluator. Validates spend velocity, category blocklists, merchant trust scores, and generates full rule traces."
    p.font.size = Pt(11)
    p.font.color.rgb = TEXT_MUTED

    # Layer 3
    add_card(s4, rx, Inches(5.25), rw, Inches(1.5))
    l3_box = s4.shapes.add_textbox(rx + Inches(0.15), Inches(5.35), rw - Inches(0.3), Inches(1.3))
    tf_l3 = l3_box.text_frame
    tf_l3.word_wrap = True
    p = tf_l3.paragraphs[0]
    p.text = "3. Ledger & Razorpay Adapter"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = ACCENT_BLUE
    p = tf_l3.add_paragraph()
    p.text = "Atomic row-level ledger reservation, HMAC-SHA256 signature verification, and 15-min background sweep for stale reservations."
    p.font.size = Pt(11)
    p.font.color.rgb = TEXT_MUTED

    add_notes(s4, (
        "Script (Scene 2 Architecture):\n"
        "Here's how it's built in three layers. Layer one: the Next.js dashboard where agents submit purchase requests and humans review "
        "escalations. Layer two: the FastAPI backend running our deterministic policy engine. Layer three: the atomic ledger and Razorpay "
        "payment adapter with HMAC verification and auto-expiring budget sweeps."
    ))

    # =========================================================================
    # SLIDE 5: The Three Decision Flows
    # =========================================================================
    s5 = prs.slides.add_slide(blank_slide_layout)
    add_bg(s5)
    add_header(s5, "Policy Engine in Action", "Three Distinct Execution Paths", 
               "Every agent intent is evaluated through strict deterministic criteria before payment gateway activation.")

    card_w = Inches(3.64)
    card_h = Inches(4.9)
    card_top = Inches(1.9)

    # Path 1: Auto-Approve
    add_card(s5, Inches(0.8), card_top, card_w, card_h, border_col=ACCENT_GREEN)
    b1 = s5.shapes.add_textbox(Inches(1.0), card_top + Inches(0.2), card_w - Inches(0.4), card_h - Inches(0.4))
    t1 = b1.text_frame
    t1.word_wrap = True
    p = t1.paragraphs[0]
    p.text = "🟢 PATH 1: AUTO-APPROVE"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = ACCENT_GREEN

    pts1 = [
        "Example: HP Copier Paper (₹800)",
        "Trigger: Under ₹1,000 auto-threshold",
        "Merchant: Staples (Allowlisted)",
        "Ledger Action: ₹800 atomically reserved",
        "Payment: Immediate Razorpay order created",
        "Outcome: Checkout opens → Paid → Settled"
    ]
    for pt in pts1:
        p = t1.add_paragraph()
        p.text = "✔ " + pt
        p.font.size = Pt(12)
        p.font.color.rgb = TEXT_WHITE if "Outcome" in pt else TEXT_MUTED
        p.space_before = Pt(8)

    # Path 2: Human Gated
    add_card(s5, Inches(4.84), card_top, card_w, card_h, border_col=ACCENT_AMBER)
    b2 = s5.shapes.add_textbox(Inches(5.04), card_top + Inches(0.2), card_w - Inches(0.4), card_h - Inches(0.4))
    t2 = b2.text_frame
    t2.word_wrap = True
    p = t2.paragraphs[0]
    p.text = "🟡 PATH 2: HUMAN GATED"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = ACCENT_AMBER

    pts2 = [
        "Example: Steelcase Ergonomic Chair (₹4,500)",
        "Trigger: Exceeds ₹1,000 threshold",
        "Safety State: PENDING_APPROVAL",
        "Ledger Action: ₹0 reserved, halt execution",
        "Human Gate: Manager types rationale & approves",
        "Outcome: Budget locks only after human sign-off"
    ]
    for pt in pts2:
        p = t2.add_paragraph()
        p.text = "⚡ " + pt
        p.font.size = Pt(12)
        p.font.color.rgb = TEXT_WHITE if "Outcome" in pt else TEXT_MUTED
        p.space_before = Pt(8)

    # Path 3: Hard Deny
    add_card(s5, Inches(8.88), card_top, card_w, card_h, border_col=ACCENT_RED)
    b3 = s5.shapes.add_textbox(Inches(9.08), card_top + Inches(0.2), card_w - Inches(0.4), card_h - Inches(0.4))
    t3 = b3.text_frame
    t3.word_wrap = True
    p = t3.paragraphs[0]
    p.text = "🔴 PATH 3: FAIL-CLOSED DENY"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = ACCENT_RED

    pts3 = [
        "Example: Casino Chips (₹1,000)",
        "Trigger: Policy blocklist (Gambling / Restricted)",
        "Safety State: INSTANT DENIED",
        "Ledger Action: Zero budget or DB lock",
        "Gateway: Razorpay never contacted",
        "Outcome: Explanatory forensic audit trail created"
    ]
    for pt in pts3:
        p = t3.add_paragraph()
        p.text = "✖ " + pt
        p.font.size = Pt(12)
        p.font.color.rgb = TEXT_WHITE if "Outcome" in pt else TEXT_MUTED
        p.space_before = Pt(8)

    add_notes(s5, (
        "Script (Scene 3 & 4 Narration):\n"
        "We demonstrate three concrete flows. Path 1: Autonomous low-value purchase below ₹1,000 passes directly to Razorpay. "
        "Path 2: High-value purchase halts in a pending approval gate until a manager reviews it. "
        "Path 3: Restricted purchases like casino gaming get instantly denied by the deterministic policy engine without touching Razorpay."
    ))

    # =========================================================================
    # SLIDE 6: Financial Safety & Ledger Integrity
    # =========================================================================
    s6 = prs.slides.add_slide(blank_slide_layout)
    add_bg(s6)
    add_header(s6, "Financial Engineering", "Zero-Trust Ledger & Gateway Hardening", 
               "Enterprise safety mechanisms to prevent double-spending, race conditions, and budget lockouts.")

    f_w = Inches(5.6)
    f_h = Inches(2.3)

    # Box 1: Atomic Reservations
    add_card(s6, Inches(0.8), Inches(1.9), f_w, f_h)
    fb1 = s6.shapes.add_textbox(Inches(1.0), Inches(2.05), f_w - Inches(0.4), f_h - Inches(0.3))
    t_fb1 = fb1.text_frame
    t_fb1.word_wrap = True
    p = t_fb1.paragraphs[0]
    p.text = "🔒 Atomic Row-Level Locking"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = ACCENT_CYAN
    p = t_fb1.add_paragraph()
    p.text = "Uses database row-level locks on budget envelopes during evaluation. Guarantees that concurrent agent requests cannot double-spend or exceed remaining envelope funds."
    p.font.size = Pt(12)
    p.font.color.rgb = TEXT_MUTED
    p.space_before = Pt(6)

    # Box 2: Client Amount Tamper Proofing
    add_card(s6, Inches(6.933), Inches(1.9), f_w, f_h)
    fb2 = s6.shapes.add_textbox(Inches(7.133), Inches(2.05), f_w - Inches(0.4), f_h - Inches(0.3))
    t_fb2 = fb2.text_frame
    t_fb2.word_wrap = True
    p = t_fb2.paragraphs[0]
    p.text = "🛡️ Server-Side Order & Tamper Guard"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = ACCENT_GREEN
    p = t_fb2.add_paragraph()
    p.text = "Razorpay orders are strictly created backend-to-backend. Client amount tampering is rejected immediately. Post-payment HMAC-SHA256 signature verification guarantees authenticity."
    p.font.size = Pt(12)
    p.font.color.rgb = TEXT_MUTED
    p.space_before = Pt(6)

    # Box 3: 15-Minute Reservation Sweep
    add_card(s6, Inches(0.8), Inches(4.5), f_w, f_h)
    fb3 = s6.shapes.add_textbox(Inches(1.0), Inches(4.65), f_w - Inches(0.4), f_h - Inches(0.3))
    t_fb3 = fb3.text_frame
    t_fb3.word_wrap = True
    p = t_fb3.paragraphs[0]
    p.text = "⏱️ Stale Reservation Auto-Sweep"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = ACCENT_AMBER
    p = t_fb3.add_paragraph()
    p.text = "If an agent reserves funds but abandons checkout, reservations automatically expire in 15 minutes via background cron sweeps, releasing funds back into the envelope."
    p.font.size = Pt(12)
    p.font.color.rgb = TEXT_MUTED
    p.space_before = Pt(6)

    # Box 4: Immutable Forensic Audit Chain
    add_card(s6, Inches(6.933), Inches(4.5), f_w, f_h)
    fb4 = s6.shapes.add_textbox(Inches(7.133), Inches(4.65), f_w - Inches(0.4), f_h - Inches(0.3))
    t_fb4 = fb4.text_frame
    t_fb4.word_wrap = True
    p = t_fb4.paragraphs[0]
    p.text = "📜 End-to-End Correlation Tracking"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = ACCENT_BLUE
    p = t_fb4.add_paragraph()
    p.text = "Every single event (Intent Created → Policy Evaluated → Funds Reserved → Checkout Rendered → Paid) carries a cryptographically traceable correlation ID."
    p.font.size = Pt(12)
    p.font.color.rgb = TEXT_MUTED
    p.space_before = Pt(6)

    add_notes(s6, (
        "Script (Scene 2 & 5):\n"
        "Notice the financial engineering details: we don't just call Razorpay APIs. We protect the ledger with row-level locks "
        "to prevent race conditions, implement HMAC verification against client tampering, and run a 15-minute sweep task so abandoned "
        "carts never permanently lock company budget."
    ))

    # =========================================================================
    # SLIDE 7: Buildathon Track 01 Alignment Table
    # =========================================================================
    s7 = prs.slides.add_slide(blank_slide_layout)
    add_bg(s7)
    add_header(s7, "Track Evaluation Alignment", "How AgentWallet Dominates Track 01 Criteria", 
               "Directly addressing every single evaluation standard set forth by the Razorpay AI Buildathon.")

    # Table Card
    t_card = add_card(s7, Inches(0.8), Inches(1.85), Inches(11.733), Inches(4.95))
    
    # Create Table
    rows, cols = 6, 3
    left = Inches(1.0)
    top = Inches(2.0)
    width = Inches(11.333)
    height = Inches(4.6)
    
    table_shape = s7.shapes.add_table(rows, cols, left, top, width, height)
    table = table_shape.table
    table.columns[0].width = Inches(3.2)
    table.columns[1].width = Inches(5.733)
    table.columns[2].width = Inches(2.4)

    headers = ["Buildathon Track 01 Bar", "AgentWallet Implementation & Proof", "Live Demo Evidence"]
    for c_idx, h_text in enumerate(headers):
        cell = table.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = CARD_BG_LIGHT
        p = cell.text_frame.paragraphs[0]
        p.text = h_text
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = ACCENT_CYAN

    data = [
        ("Explainable Money Action", "Deterministic Rule Trace Tree with reason codes for each policy condition.", "Scene 3: HP Paper Rule Trace"),
        ("Bounded & Gated", "Category budget envelopes, auto-approval thresholds & manager sign-off.", "Scene 4: Chair Escalation Gate"),
        ("Show the Audit Trail", "Immutable chronological events log with correlation IDs & payload diffs.", "Scene 5: Audit Trail Tab"),
        ("One Failure Handled Gracefully", "Policy blocklist detects gambling/forbidden spend and fails closed cleanly.", "Scene 4: Casino Chips Deny"),
        ("Uses Razorpay Test Mode", "Real order creation via Razorpay Orders API + Standard Checkout.js.", "Scene 3 & 5: Razorpay Dashboard")
    ]

    for r_idx, row_data in enumerate(data):
        for c_idx, val in enumerate(row_data):
            cell = table.cell(r_idx + 1, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = CARD_BG if r_idx % 2 == 0 else CARD_BG_LIGHT
            p = cell.text_frame.paragraphs[0]
            p.text = val
            p.font.size = Pt(11)
            p.font.color.rgb = TEXT_WHITE if c_idx == 0 else (ACCENT_GREEN if c_idx == 2 else TEXT_MUTED)

    add_notes(s7, (
        "Judges Alignment:\n"
        "Point out that the project was purpose-built against Track 01's exact prompt. Every single keyword in the judging criteria "
        "— explainable, bounded, gated, audit trail, failure handled gracefully, and Razorpay test APIs — is provable in the live demo."
    ))

    # =========================================================================
    # SLIDE 8: Live Demo Walkthrough
    # =========================================================================
    s8 = prs.slides.add_slide(blank_slide_layout)
    add_bg(s8)
    add_header(s8, "Live Demonstration", "Three Concrete Demo Scenarios in 5 Minutes", 
               "Full walkthrough of the Next.js frontend, FastAPI backend, and Razorpay Test Mode integration.")

    step_w = Inches(3.64)
    step_h = Inches(4.9)
    step_top = Inches(1.9)

    # Demo 1
    add_card(s8, Inches(0.8), step_top, step_w, step_h)
    d1_box = s8.shapes.add_textbox(Inches(1.0), step_top + Inches(0.2), step_w - Inches(0.4), step_h - Inches(0.4))
    t1 = d1_box.text_frame
    t1.word_wrap = True
    p = t1.paragraphs[0]
    p.text = "Step 1: Auto-Approved Purchase"
    p.font.size = Pt(15)
    p.font.bold = True
    p.font.color.rgb = ACCENT_GREEN
    
    d_pts1 = [
        "Select 'HP Copier Paper' (₹800)",
        "Backend policy verifies budget available & allowlisted vendor Staples",
        "Deterministic APPROVE in < 15ms",
        "Live Razorpay order_XXX generated",
        "Test payment completed with 4111 card",
        "State transitions to PAID with signature verified"
    ]
    for dp in d_pts1:
        p = t1.add_paragraph()
        p.text = "▸ " + dp
        p.font.size = Pt(12)
        p.font.color.rgb = TEXT_MUTED
        p.space_before = Pt(8)

    # Demo 2
    add_card(s8, Inches(4.84), step_top, step_w, step_h)
    d2_box = s8.shapes.add_textbox(Inches(5.04), step_top + Inches(0.2), step_w - Inches(0.4), step_h - Inches(0.4))
    t2 = d2_box.text_frame
    t2.word_wrap = True
    p = t2.paragraphs[0]
    p.text = "Step 2: Manager Approval Gate"
    p.font.size = Pt(15)
    p.font.bold = True
    p.font.color.rgb = ACCENT_AMBER

    d_pts2 = [
        "Select 'Ergonomic Chair' (₹4,500)",
        "Exceeds ₹1,000 threshold",
        "Policy halts in PENDING_APPROVAL",
        "Zero money moved, no checkout order",
        "Manager inputs business justification",
        "Click Approve → Pay button unlocks instantly"
    ]
    for dp in d_pts2:
        p = t2.add_paragraph()
        p.text = "▸ " + dp
        p.font.size = Pt(12)
        p.font.color.rgb = TEXT_MUTED
        p.space_before = Pt(8)

    # Demo 3
    add_card(s8, Inches(8.88), step_top, step_w, step_h)
    d3_box = s8.shapes.add_textbox(Inches(9.08), step_top + Inches(0.2), step_w - Inches(0.4), step_h - Inches(0.4))
    t3 = d3_box.text_frame
    t3.word_wrap = True
    p = t3.paragraphs[0]
    p.text = "Step 3: Forensic Audit & Deny"
    p.font.size = Pt(15)
    p.font.bold = True
    p.font.color.rgb = ACCENT_RED

    d_pts3 = [
        "Select 'Casino Gaming Chips' (₹1,000)",
        "Instant policy rejection (Restricted Category)",
        "Clean fail-closed behavior",
        "Switch to Razorpay Dashboard to show real captured order IDs",
        "Inspect Audit Trail tab with chronological event stream & correlation IDs"
    ]
    for dp in d_pts3:
        p = t3.add_paragraph()
        p.text = "▸ " + dp
        p.font.size = Pt(12)
        p.font.color.rgb = TEXT_MUTED
        p.space_before = Pt(8)

    add_notes(s8, (
        "Script (Scene 3, 4, 5 live demo):\n"
        "Highlight the transition between the three scenarios. Emphasize that the Razorpay order ID is real and visible directly "
        "in the Razorpay Test Mode dashboard. Then switch to the Audit Trail tab to show the tamper-proof ledger."
    ))

    # =========================================================================
    # SLIDE 9: Future Scope & Roadmap (RazorpayX)
    # =========================================================================
    s9 = prs.slides.add_slide(blank_slide_layout)
    add_bg(s9)
    add_header(s9, "Future Scope & Expansion", "Extending AgentWallet into the Razorpay Ecosystem", 
               "From merchant checkout governance to autonomous corporate treasury and vendor payouts.")

    rw_w = Inches(5.6)
    rw_h = Inches(4.9)

    # Left: RazorpayX Payouts & Corporate Cards
    add_card(s9, Inches(0.8), Inches(1.9), rw_w, rw_h, border_col=ACCENT_BLUE)
    rx_box = s9.shapes.add_textbox(Inches(1.0), Inches(2.1), rw_w - Inches(0.4), rw_h - Inches(0.4))
    tf_rx = rx_box.text_frame
    tf_rx.word_wrap = True
    p = tf_rx.paragraphs[0]
    p.text = "🚀 1. Outbound Commerce via RazorpayX"
    p.font.size = Pt(17)
    p.font.bold = True
    p.font.color.rgb = ACCENT_CYAN

    rx_items = [
        ("Autonomous Vendor Payouts", "Agents autonomously disburse contractor or supplier payments via RazorpayX Payouts API once milestones are verified."),
        ("Virtual Corporate Cards", "Programmatically issue single-use or purpose-bound virtual cards for AI agents with hardware-enforced spending limits."),
        ("Multi-Currency Treasury", "Enable global agent-to-agent procurement across USD, EUR, and INR with automated FX risk policy checks.")
    ]
    for title, desc in rx_items:
        p = tf_rx.add_paragraph()
        p.text = "• " + title
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = TEXT_WHITE
        p.space_before = Pt(10)
        p = tf_rx.add_paragraph()
        p.text = desc
        p.font.size = Pt(11)
        p.font.color.rgb = TEXT_MUTED

    # Right: Enterprise Production Security
    add_card(s9, Inches(6.933), Inches(1.9), rw_w, rw_h, border_col=ACCENT_GREEN)
    sec_box = s9.shapes.add_textbox(Inches(7.133), Inches(2.1), rw_w - Inches(0.4), rw_h - Inches(0.4))
    tf_sec = sec_box.text_frame
    tf_sec.word_wrap = True
    p = tf_sec.paragraphs[0]
    p.text = "🔒 2. Enterprise Governance & Security"
    p.font.size = Pt(17)
    p.font.bold = True
    p.font.color.rgb = ACCENT_GREEN

    sec_items = [
        ("Razorpay Thirdwatch AI Fraud Shield", "Leverage Thirdwatch machine learning models in tandem with deterministic rules to detect anomalous agent purchasing behavior."),
        ("FIDO2 WebAuthn Passkeys for Approvals", "Managers approve high-value transactions using biometrics (TouchID / FaceID) signed with enterprise hardware tokens."),
        ("Cryptographic Merkle Audit Logs", "Hash-chained immutable audit ledger for external compliance and financial audit certification (SOC2 / ISO27001).")
    ]
    for title, desc in sec_items:
        p = tf_sec.add_paragraph()
        p.text = "• " + title
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = TEXT_WHITE
        p.space_before = Pt(10)
        p = tf_sec.add_paragraph()
        p.text = desc
        p.font.size = Pt(11)
        p.font.color.rgb = TEXT_MUTED

    add_notes(s9, (
        "Script (Scene 6 Future Scope):\n"
        "For future scope, two exciting directions: First, integrating RazorpayX for outbound autonomous vendor payouts and "
        "virtual corporate card issuance with per-agent limits. Second, enterprise security: Merkle-tree signed audit chains, "
        "FIDO2 passkeys for managers, and Razorpay Thirdwatch for real-time AI anomaly detection."
    ))

    # =========================================================================
    # SLIDE 10: Conclusion & Summary
    # =========================================================================
    s10 = prs.slides.add_slide(blank_slide_layout)
    add_bg(s10)

    # Big Final Banner Card
    fin_card = add_card(s10, Inches(0.8), Inches(1.1), Inches(11.733), Inches(5.3), bg_col=CARD_BG, border_col=CARD_BORDER)

    fin_box = s10.shapes.add_textbox(Inches(1.4), Inches(1.5), Inches(10.5), Inches(4.5))
    tf_fin = fin_box.text_frame
    tf_fin.word_wrap = True
    
    p = tf_fin.paragraphs[0]
    p.text = "AGENTIC COMMERCE IS INEVITABLE."
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = ACCENT_CYAN

    p = tf_fin.add_paragraph()
    p.text = "AgentWallet Makes It Safe, Auditable, and Razorpay-Native."
    p.font.size = Pt(32)
    p.font.bold = True
    p.font.color.rgb = TEXT_WHITE
    p.space_before = Pt(8)

    p = tf_fin.add_paragraph()
    p.text = (
        "• Purpose-Bound Spending Authority instead of raw credentials.\n"
        "• The Agent Proposes, The Policy Engine Disposes (Zero LLM in financial decisioning).\n"
        "• Deterministic Guardrails: Budget envelopes, velocity caps, and auto-approval limits.\n"
        "• Built on Razorpay Standard Checkout & Orders API with full HMAC cryptographic integrity.\n"
        "• Immutable forensic audit trail linking intent, approval, reservation, and settlement."
    )
    p.font.size = Pt(14)
    p.font.color.rgb = TEXT_MUTED
    p.space_before = Pt(20)

    p = tf_fin.add_paragraph()
    p.text = "Thank you!  •  Razorpay AI Buildathon 2026 Submission  •  Track 01"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = ACCENT_GREEN
    p.space_before = Pt(24)

    add_notes(s10, (
        "Closing Script:\n"
        "AgentWallet is the governance layer that makes autonomous AI commerce safe, auditable, and Razorpay-native. "
        "Every money action explainable, bounded, and gated. Thank you for watching!"
    ))

    # Save presentation
    output_path = "/Users/ayushsrivastava/Projects/Razorpay/AgentWallet_Presentation.pptx"
    prs.save(output_path)
    print(f"Presentation successfully saved to {output_path}")

if __name__ == "__main__":
    create_deck()

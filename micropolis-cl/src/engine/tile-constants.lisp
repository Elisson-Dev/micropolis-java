;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Symbolic tile IDs, bit masks, auto-connection tables, and tile predicates
;;;; matching TileConstants.java.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Tile ID constants
;;; ============================================================================

(defconstant +clear+ -1)
(defconstant +dirt+ 0)
(defconstant +river+ 2)
(defconstant +redge+ 3)
(defconstant +channel+ 4)
(defconstant +rivedge+ 5)
(defconstant +firstrivedge+ 5)
(defconstant +lastrivedge+ 20)
(defconstant +treebase+ 21)
(defconstant +woods-low+ 21)
(defconstant +woods+ 37)
(defconstant +woods-high+ 39)
(defconstant +woods2+ 40)
(defconstant +woods5+ 43)
(defconstant +rubble+ 44)
(defconstant +lastrubble+ 47)
(defconstant +flood+ 48)
(defconstant +lastflood+ 51)
(defconstant +radtile+ 52)
(defconstant +fire+ 56)

(defconstant +roadbase+ 64)
(defconstant +hbridge+ 64)
(defconstant +vbridge+ 65)
(defconstant +roads+ 66)
(defconstant +roads2+ 67)
(defconstant +roads3+ 68)
(defconstant +roads4+ 69)
(defconstant +roads5+ 70)
(defconstant +roads6+ 71)
(defconstant +roads7+ 72)
(defconstant +roads8+ 73)
(defconstant +roads9+ 74)
(defconstant +roads10+ 75)
(defconstant +intersection+ 76)
(defconstant +hroadpower+ 77)
(defconstant +vroadpower+ 78)
(defconstant +brwh+ 79)
(defconstant +ltrfbase+ 80)
(defconstant +brwv+ 95)
(defconstant +htrfbase+ 144)
(defconstant +lastroad+ 206)

(defconstant +powerbase+ 208)
(defconstant +hpower+ 208)
(defconstant +vpower+ 209)
(defconstant +lhpower+ 210)
(defconstant +lvpower+ 211)
(defconstant +lvpower2+ 212)
(defconstant +lvpower3+ 213)
(defconstant +lvpower4+ 214)
(defconstant +lvpower5+ 215)
(defconstant +lvpower6+ 216)
(defconstant +lvpower7+ 217)
(defconstant +lvpower8+ 218)
(defconstant +lvpower9+ 219)
(defconstant +lvpower10+ 220)
(defconstant +railhpowerv+ 221)
(defconstant +railvpowerh+ 222)
(defconstant +lastpower+ 222)

(defconstant +railbase+ 224)
(defconstant +hrail+ 224)
(defconstant +vrail+ 225)
(defconstant +lhrail+ 226)
(defconstant +lvrail+ 227)
(defconstant +lvrail2+ 228)
(defconstant +lvrail3+ 229)
(defconstant +lvrail4+ 230)
(defconstant +lvrail5+ 231)
(defconstant +lvrail6+ 232)
(defconstant +lvrail7+ 233)
(defconstant +lvrail8+ 234)
(defconstant +lvrail9+ 235)
(defconstant +lvrail10+ 236)
(defconstant +hrailroad+ 237)
(defconstant +vrailroad+ 238)
(defconstant +lastrail+ 238)

(defconstant +resbase+ 240)
(defconstant +resclr+ 244)
(defconstant +house+ 249)
(defconstant +lhthr+ 249)
(defconstant +hhthr+ 260)
(defconstant +rzb+ 265)
(defconstant +hospital+ 409)
(defconstant +church+ 418)

(defconstant +combase+ 423)
(defconstant +comclr+ 427)
(defconstant +czb+ 436)

(defconstant +indbase+ 612)
(defconstant +indclr+ 616)
(defconstant +izb+ 625)

(defconstant +portbase+ 693)
(defconstant +port+ 698)
(defconstant +airport+ 716)
(defconstant +powerplant+ 750)
(defconstant +firestation+ 765)
(defconstant +policestation+ 774)
(defconstant +stadium+ 784)
(defconstant +fullstadium+ 800)
(defconstant +nuclear+ 816)
(defconstant +lastzone+ 826)

(defconstant +lightningbolt+ 827)
(defconstant +hbrdg0+ 828)
(defconstant +hbrdg1+ 829)
(defconstant +hbrdg2+ 830)
(defconstant +hbrdg3+ 831)
(defconstant +fountain+ 840)
(defconstant +tinyexp+ 860)
(defconstant +lasttinyexp+ 867)
(defconstant +footballgame1+ 932)
(defconstant +footballgame2+ 940)
(defconstant +vbrdg0+ 948)
(defconstant +vbrdg1+ 949)
(defconstant +vbrdg2+ 950)
(defconstant +vbrdg3+ 951)
(defconstant +last-tile+ 956)

;;; ============================================================================
;;; Status bit masks (16-bit cell encoding)
;;; ============================================================================

(defconstant +pwrbit+  32768) ; #x8000 (bit 15)
(defconstant +condbit+ 16384) ; #x4000 (bit 14 - synthesized on .cty save)
(defconstant +burnbit+ 8192)  ; #x2000 (bit 13 - synthesized on .cty save)
(defconstant +bullbit+ 4096)  ; #x1000 (bit 12 - synthesized on .cty save)
(defconstant +animbit+ 2048)  ; #x0800 (bit 11 - synthesized on .cty save)
(defconstant +zonebit+ 1024)  ; #x0400 (bit 10 - synthesized on .cty save)
(defconstant +allbits+ 64512) ; #xFC00 (upper 6 bits)
(defconstant +lomask+  1023)  ; #x03FF (lower 10 bits)

;;; ============================================================================
;;; 4-bit neighbor auto-connection tables (N=1, E=2, S=4, W=8)
;;; ============================================================================

(defparameter +road-table+
  (make-array 16 :element-type '(unsigned-byte 16)
              :initial-contents
              (list +roads+  +roads2+  +roads+  +roads3+
                    +roads2+ +roads2+  +roads4+ +roads8+
                    +roads+  +roads6+  +roads+  +roads7+
                    +roads5+ +roads10+ +roads9+ +intersection+)))

(defparameter +rail-table+
  (make-array 16 :element-type '(unsigned-byte 16)
              :initial-contents
              (list +lhrail+ +lvrail+  +lhrail+ +lvrail2+
                    +lvrail+ +lvrail+  +lvrail3+ +lvrail7+
                    +lhrail+ +lvrail5+ +lhrail+ +lvrail6+
                    +lvrail4+ +lvrail9+ +lvrail8+ +lvrail10+)))

(defparameter +wire-table+
  (make-array 16 :element-type '(unsigned-byte 16)
              :initial-contents
              (list +lhpower+ +lvpower+  +lhpower+ +lvpower2+
                    +lvpower+ +lvpower+  +lvpower3+ +lvpower7+
                    +lhpower+ +lvpower5+ +lhpower+ +lvpower6+
                    +lvpower4+ +lvpower9+ +lvpower8+ +lvpower10+)))

;;; ============================================================================
;;; Tile query predicates (expecting tile already masked with +lomask+)
;;; ============================================================================

(declaim (inline can-auto-bulldoze-rrw-p can-auto-bulldoze-z-p
                 tile-behavior tile-description-number tile-pollution-value
                 tile-animated-p tile-combustible-p tile-conductive-p
                 tile-over-water-p tile-dozeable-p tile-zone-center-p
                 tile-rubble-p tile-tree-p tile-road-p tile-rail-p
                 neutralize-road))

(defun can-auto-bulldoze-rrw-p (tile)
  (or (<= +firstrivedge+ tile +lastrubble+)
      (<= +tinyexp+ tile +lasttinyexp+)))

(defun can-auto-bulldoze-z-p (tile)
  (or (<= +firstrivedge+ tile +lastrubble+)
      (<= (+ +powerbase+ 2) tile (+ +powerbase+ 12))
      (<= +tinyexp+ tile +lasttinyexp+)))

(defun tile-behavior (tile)
  (let ((spec (get-tile-spec tile)))
    (when spec (tile-spec-behavior spec))))

(defun tile-description-number (tile)
  (let ((spec (get-tile-spec tile)))
    (if spec (tile-spec-description-number spec) -1)))

(defun tile-pollution-value (tile)
  (let ((spec (get-tile-spec tile)))
    (if spec (tile-spec-pollution-value spec) 0)))

(defun tile-animated-p (tile)
  (let ((spec (get-tile-spec tile)))
    (and spec (not (null (tile-spec-anim-next spec))))))

(defun tile-zone-center-p (tile)
  (let ((spec (get-tile-spec tile)))
    (and spec (tile-spec-zone spec))))

(defun tile-arsonable-p (tile)
  (and (not (tile-zone-center-p tile))
       (<= +lhthr+ tile +lastzone+)))

(defun tile-combustible-p (tile)
  (let ((spec (get-tile-spec tile)))
    (and spec (tile-spec-can-burn spec))))

(defun tile-road-p (tile)
  (and (>= tile +roadbase+) (< tile +powerbase+)))

(defun tile-bridge-p (tile)
  (and (tile-road-p tile) (not (tile-combustible-p tile))))

(defun tile-conductive-p (tile)
  (let ((spec (get-tile-spec tile)))
    (and spec (tile-spec-can-conduct spec))))

(defun tile-indestructible-p (tile)
  (and (>= tile +rubble+) (< tile +roadbase+)))

(defun tile-indestructible2-p (tile)
  (and (>= tile +flood+) (< tile +roadbase+)))

(defun tile-over-water-p (tile)
  (let ((spec (get-tile-spec tile)))
    (and spec (tile-spec-over-water spec))))

(defun tile-rubble-p (tile)
  (<= +rubble+ tile +lastrubble+))

(defun tile-tree-p (tile)
  (<= +woods-low+ tile +woods-high+))

(defun tile-vulnerable-p (tile)
  (and (<= +resbase+ tile +lastzone+)
       (not (tile-zone-center-p tile))))

(defun tile-wet-p (tile)
  (or (= tile +powerbase+)
      (= tile (1+ +powerbase+))
      (= tile +railbase+)
      (= tile (1+ +railbase+))
      (= tile +brwh+)
      (= tile +brwv+)))

(defun zone-size-for (tile)
  (assert (tile-zone-center-p tile))
  (let ((spec (get-tile-spec tile)))
    (when spec (tile-spec-building-size spec))))

(defun tile-constructed-p (tile)
  (>= tile +roadbase+))

(defun tile-river-edge-p (tile)
  (<= +firstrivedge+ tile +lastrivedge+))

(defun tile-dozeable-p (tile)
  (let ((spec (get-tile-spec tile)))
    (and spec (tile-spec-can-bulldoze spec))))

(defun tile-floodable-p (tile)
  (or (= tile +dirt+)
      (and (tile-dozeable-p tile)
           (tile-combustible-p tile))))

(defun tile-road-any-p (tile)
  (or (and (>= tile +roadbase+) (< tile +powerbase+))
      (= tile +hrailroad+)
      (= tile +vrailroad+)))

(defun neutralize-road (tile)
  (if (<= +roadbase+ tile +lastroad+)
      (+ (logand (- tile +roadbase+) #xF) +roadbase+)
      tile))

(defun tile-road-dynamic-p (tile)
  (let ((tmp (neutralize-road tile)))
    (<= +roads+ tmp +intersection+)))

(defun road-connects-east-p (tile)
  (let ((t0 (neutralize-road tile)))
    (and (or (= t0 +vrailroad+) (<= +roadbase+ t0 +vroadpower+))
         (/= t0 +vroadpower+)
         (/= t0 +hrailroad+)
         (/= t0 +vbridge+))))

(defun road-connects-west-p (tile)
  (road-connects-east-p tile))

(defun road-connects-north-p (tile)
  (let ((t0 (neutralize-road tile)))
    (and (or (= t0 +hrailroad+) (<= +roadbase+ t0 +vroadpower+))
         (/= t0 +hroadpower+)
         (/= t0 +vrailroad+)
         (/= t0 +roadbase+))))

(defun road-connects-south-p (tile)
  (road-connects-north-p tile))

(defun tile-rail-p (tile)
  (and (>= tile +railbase+) (< tile +resbase+)))

(defun tile-rail-any-p (tile)
  (or (and (>= tile +railbase+) (< tile +resbase+))
      (= tile +railhpowerv+)
      (= tile +railvpowerh+)))

(defun tile-rail-dynamic-p (tile)
  (<= +lhrail+ tile +lvrail10+))

(defun rail-connects-east-p (tile)
  (let ((t0 (neutralize-road tile)))
    (and (<= +railhpowerv+ t0 +vrailroad+)
         (/= t0 +railvpowerh+)
         (/= t0 +vrailroad+)
         (/= t0 +vrail+))))

(defun rail-connects-west-p (tile)
  (rail-connects-east-p tile))

(defun rail-connects-north-p (tile)
  (let ((t0 (neutralize-road tile)))
    (and (<= +railhpowerv+ t0 +vrailroad+)
         (/= t0 +railhpowerv+)
         (/= t0 +hrailroad+)
         (/= t0 +hrail+))))

(defun rail-connects-south-p (tile)
  (rail-connects-north-p tile))

(defun tile-wire-dynamic-p (tile)
  (<= +lhpower+ tile +lvpower10+))

(defun wire-connects-east-p (tile)
  (let ((nt (neutralize-road tile)))
    (and (tile-conductive-p tile)
         (/= nt +hpower+)
         (/= nt +hroadpower+)
         (/= nt +railhpowerv+))))

(defun wire-connects-west-p (tile)
  (wire-connects-east-p tile))

(defun wire-connects-north-p (tile)
  (let ((nt (neutralize-road tile)))
    (and (tile-conductive-p tile)
         (/= nt +vpower+)
         (/= nt +vroadpower+)
         (/= nt +railvpowerh+))))

(defun wire-connects-south-p (tile)
  (wire-connects-north-p tile))

(defun tile-commercial-zone-p (tile)
  (let ((spec (get-tile-spec tile)))
    (when spec
      (when (tile-spec-owner spec)
        (setf spec (tile-spec-owner spec)))
      (tile-spec-boolean-attribute spec "commercial-zone"))))

(defun tile-hospital-or-church-p (tile)
  (and (>= tile +hospital+) (< tile +combase+)))

(defun tile-industrial-zone-p (tile)
  (let ((spec (get-tile-spec tile)))
    (when spec
      (when (tile-spec-owner spec)
        (setf spec (tile-spec-owner spec)))
      (tile-spec-boolean-attribute spec "industrial-zone"))))

(defun tile-residential-clear-p (tile)
  (<= +resbase+ tile (+ +resbase+ 8)))

(defun tile-residential-zone-p (tile)
  (and (>= tile +resbase+) (< tile +hospital+)))

(defun tile-residential-zone-any-p (tile)
  (let ((spec (get-tile-spec tile)))
    (when spec
      (when (tile-spec-owner spec)
        (setf spec (tile-spec-owner spec)))
      (tile-spec-boolean-attribute spec "residential-zone"))))

(defun tile-zone-any-p (tile)
  (>= tile +resbase+))

(defun residential-zone-pop (tile)
  (tile-spec-population (get-tile-spec tile)))

(defun commercial-zone-pop (tile)
  (truncate (tile-spec-population (get-tile-spec tile)) 8))

(defun industrial-zone-pop (tile)
  (truncate (tile-spec-population (get-tile-spec tile)) 8))

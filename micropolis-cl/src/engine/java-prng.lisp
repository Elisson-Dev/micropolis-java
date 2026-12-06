;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Exact 48-bit Linear Congruential Generator matching java.util.Random,
;;;; enabling bit-for-bit deterministic parity with MicropolisJ.

(in-package #:micropolis-cl.engine)

(defconstant +jrand-multiplier+ #x5DEECE66D)
(defconstant +jrand-addend+ #xB)
(defconstant +jrand-mask+ (1- (ash 1 48)))

(defstruct (java-random (:constructor %make-java-random (seed)))
  "Deterministic PRNG matching java.util.Random (48-bit LCG)."
  (seed 0 :type (unsigned-byte 48)))

(defun %scramble-seed (seed)
  (logand (logxor seed +jrand-multiplier+) +jrand-mask+))

(defun make-java-random (&optional (seed (get-internal-real-time)))
  "Creates a Java-compatible PRNG initialized with SEED."
  (%make-java-random (%scramble-seed seed)))

(defun jrand-set-seed (rng seed)
  "Resets RNG to the scrambled 48-bit state for SEED."
  (setf (java-random-seed rng) (%scramble-seed seed))
  rng)

(declaim (inline jrand-next))
(defun jrand-next (rng bits)
  "Advances RNG one step and returns an unsigned BITS-bit integer (1 <= bits <= 32)."
  (declare (type java-random rng)
           (type (integer 1 32) bits))
  (let ((next-seed (logand (+ (* (java-random-seed rng) +jrand-multiplier+)
                              +jrand-addend+)
                           +jrand-mask+)))
    (setf (java-random-seed rng) next-seed)
    (ash next-seed (- bits 48))))

(defun %u32->s32 (u)
  (if (logbitp 31 u)
      (- u #x100000000)
      u))

(defun jrand-next-int (rng &optional bound)
  "Matches java.util.Random.nextInt() and nextInt(int bound)."
  (declare (type java-random rng))
  (if (null bound)
      (%u32->s32 (jrand-next rng 32))
      (progn
        (when (<= bound 0)
          (error "bound must be positive, got ~A" bound))
        ;; Power-of-two fast path (exact JDK algorithm)
        (if (= bound (logand bound (- bound)))
            (ash (* bound (jrand-next rng 31)) -31)
            (loop
              (let* ((bits (jrand-next rng 31))
                     (val (mod bits bound)))
                (when (>= (+ (- bits val) (1- bound)) 0)
                  ;; Check 32-bit signed overflow exactly like Java:
                  ;; (bits - val + (bound - 1) < 0) in 32-bit signed arithmetic
                  (let ((sum (+ (- bits val) (1- bound))))
                    (unless (logbitp 31 (logand sum #xFFFFFFFF))
                      (return val))))))))))

(defun jrand-next-long (rng)
  "Matches java.util.Random.nextLong() returning a signed 64-bit integer."
  (let* ((hi (%u32->s32 (jrand-next rng 32)))
         (lo (%u32->s32 (jrand-next rng 32)))
         (raw (logand (+ (ash hi 32) lo) #xFFFFFFFFFFFFFFFF)))
    (if (logbitp 63 raw)
        (- raw #x10000000000000000)
        raw)))

(defun jrand-next-double (rng)
  "Matches java.util.Random.nextDouble() in [0.0d0, 1.0d0)."
  (let ((hi (jrand-next rng 26))
        (lo (jrand-next rng 27)))
    (/ (float (+ (ash hi 27) lo) 1.0d0)
       (float (ash 1 53) 1.0d0))))

(defun jrand-next-boolean (rng)
  "Matches java.util.Random.nextBoolean()."
  (/= 0 (jrand-next rng 1)))

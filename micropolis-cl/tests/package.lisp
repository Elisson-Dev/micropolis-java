;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Lightweight zero-dependency test harness so engine tests run on bare SBCL
;;;; even before Quicklisp is bootstrapped.

(defpackage #:micropolis-cl.tests
  (:use #:cl #:micropolis-cl.engine)
  (:export #:deftest
           #:check
           #:run-all-tests))

(in-package #:micropolis-cl.tests)

(defvar *tests* nil)
(defvar *pass-count* 0)
(defvar *fail-count* 0)
(defvar *current-test* nil)

(defmacro deftest (name () &body body)
  `(progn
     (defun ,name ()
       (let ((*current-test* ',name))
         ,@body))
     (pushnew ',name *tests*)
     ',name))

(defmacro check (form &optional message)
  `(if ,form
       (incf *pass-count*)
       (progn
         (incf *fail-count*)
         (format *error-output* "~&FAIL [~A]: ~S~@[ — ~A~]~%"
                 *current-test* ',form ,message))))

(defun run-all-tests ()
  (let ((*pass-count* 0)
        (*fail-count* 0))
    (dolist (test-fn (reverse *tests*))
      (format t "~&Running ~A...~%" test-fn)
      (funcall test-fn))
    (format t "~&========================================~%")
    (format t "Results: ~D passed, ~D failed~%" *pass-count* *fail-count*)
    (format t "========================================~%")
    (zerop *fail-count*)))

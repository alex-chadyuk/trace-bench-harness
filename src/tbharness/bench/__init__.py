"""Benchmark versions and scoring: pins, scoring environments, launching a scoring program.

The harness never imports the benchmark. Each benchmark version has a conda environment of its
own, and scoring is a separate process run by that environment's interpreter (PRD
Non-Negotiable 6).
"""

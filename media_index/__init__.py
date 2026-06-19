"""Shared media index — a small local catalog that several of Hunter's
literature/media apps (Parallel Reader, audiobook generator, ebook AV reader)
can point at so an uploaded file is visible to all of them.

Standalone + additive: nothing here is imported by the Parallel Reader app at
runtime. Turn it on by running this service and pointing each app's client at
it (see docs/spec-shared-media-index.md).
"""

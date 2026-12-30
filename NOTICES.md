# Third-party notices

The original Hirsel source in `hirsel.ai/h2` is licensed under the MIT license.

## IETF RFC 7541 (HPACK static table)

- **Upstream:** https://www.rfc-editor.org/rfc/rfc7541.txt (May 2015, Appendix A; and test-only Appendix C examples in `laws/vectors.hirsel`)
- **Revision:** RFC 7541 (May 2015)
- **Files:** `hpack_tables.hirsel` (and test-only `laws/vectors.hirsel`)
- **Status:** Changed — Appendix A static header table transcribed into Hirsel data tables.
- **License:** Revised BSD License (IETF Trust Legal Provisions, https://trustee.ietf.org/documents/trust-legal-provisions/tlp-5/)

```text
Copyright (c) 2015 IETF Trust and the persons identified as authors of the code. All
rights reserved.

Redistribution and use in source and binary forms, with or without modification, are
permitted provided that the following conditions are met:

Redistributions of source code must retain the above copyright notice, this list of
conditions and the following disclaimer.

Redistributions in binary form must reproduce the above copyright notice, this list
of conditions and the following disclaimer in the documentation and/or other
materials provided with the distribution.

Neither the name of Internet Society, IETF or IETF Trust, nor the names of specific
contributors, may be used to endorse or promote products derived from this software
without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS “AS IS” AND ANY
EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED.
IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT,
INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT
NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
POSSIBILITY OF SUCH DAMAGE.
```

## Test-only fixtures (outside published package)

### summerwind/h2spec

- **Upstream:** https://github.com/summerwind/h2spec
- **Revision:** `af83a65f0b6273ef38bf778d400d98892e7653d8`
- **Files:** `laws/h2spec_twin.hirsel` (restates test frames and accepted outcomes case by case; no h2spec code is included)
- **License:** MIT

```text
The MIT License

Copyright (c) 2014 Moto Ishizawa

Permission is hereby granted, free of charge, to any person obtaining
a copy of this software and associated documentation files (the
"Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to
permit persons to whom the Software is furnished to do so, subject to
the following conditions:

The above copyright notice and this permission notice shall be
included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

### http2jp/hpack-test-case

- **Upstream:** https://github.com/http2jp/hpack-test-case
- **Revision:** `8a1406e7d14bfcb6c046021f13cc15cfb162726d`
- **Files:** `laws/hpack_test_case/` (wire blocks and SHA-256 digests of raw-data header lists)
- **License:** MIT — see `laws/hpack_test_case/LICENSE-hpack-test-case`.

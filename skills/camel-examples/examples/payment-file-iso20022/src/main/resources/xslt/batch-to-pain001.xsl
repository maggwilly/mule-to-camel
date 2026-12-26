<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="3.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:xj="http://camel.apache.org/component/xj"
    xmlns:f="urn:camelx:templates:functions"
    xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.09"
    exclude-result-prefixes="xs xj f">

  <xsl:output method="xml" encoding="UTF-8" indent="yes"/>

  <xsl:function name="f:value" as="xs:string">
    <xsl:param name="node" as="element()"/>
    <xsl:param name="name" as="xs:string"/>
    <xsl:sequence select="string($node/*[@xj:name = $name])"/>
  </xsl:function>

  <xsl:template match="/*">
    <xsl:variable name="debtor" select="*[@xj:name = 'debtor']"/>
    <xsl:variable name="payments" select="*[@xj:name = 'payments']/*"/>
    <xsl:variable name="count" select="count($payments)"/>
    <xsl:variable name="sum" select="format-number(sum($payments ! xs:decimal(f:value(., 'amount'))), '0.00')"/>
    <Document>
      <CstmrCdtTrfInitn>
        <GrpHdr>
          <MsgId><xsl:value-of select="f:value(., 'messageId')"/></MsgId>
          <CreDtTm><xsl:value-of select="f:value(., 'createdAt')"/></CreDtTm>
          <NbOfTxs><xsl:value-of select="$count"/></NbOfTxs>
          <CtrlSum><xsl:value-of select="$sum"/></CtrlSum>
          <InitgPty>
            <Nm><xsl:value-of select="f:value($debtor, 'name')"/></Nm>
          </InitgPty>
        </GrpHdr>
        <PmtInf>
          <PmtInfId><xsl:value-of select="f:value(., 'messageId')"/>-1</PmtInfId>
          <PmtMtd>TRF</PmtMtd>
          <BtchBookg>true</BtchBookg>
          <NbOfTxs><xsl:value-of select="$count"/></NbOfTxs>
          <CtrlSum><xsl:value-of select="$sum"/></CtrlSum>
          <PmtTpInf>
            <SvcLvl>
              <Cd>SEPA</Cd>
            </SvcLvl>
          </PmtTpInf>
          <ReqdExctnDt>
            <Dt><xsl:value-of select="f:value(., 'executionDate')"/></Dt>
          </ReqdExctnDt>
          <Dbtr>
            <Nm><xsl:value-of select="f:value($debtor, 'name')"/></Nm>
          </Dbtr>
          <DbtrAcct>
            <Id>
              <IBAN><xsl:value-of select="f:value($debtor, 'iban')"/></IBAN>
            </Id>
          </DbtrAcct>
          <DbtrAgt>
            <FinInstnId>
              <BICFI><xsl:value-of select="f:value($debtor, 'bic')"/></BICFI>
            </FinInstnId>
          </DbtrAgt>
          <ChrgBr>SLEV</ChrgBr>
          <xsl:for-each select="$payments">
            <CdtTrfTxInf>
              <PmtId>
                <InstrId><xsl:value-of select="f:value(., 'paymentId')"/></InstrId>
                <EndToEndId><xsl:value-of select="f:value(., 'endToEndId')"/></EndToEndId>
              </PmtId>
              <Amt>
                <InstdAmt Ccy="{f:value(., 'currency')}"><xsl:value-of select="f:value(., 'amount')"/></InstdAmt>
              </Amt>
              <CdtrAgt>
                <FinInstnId>
                  <BICFI><xsl:value-of select="f:value(., 'creditorBic')"/></BICFI>
                </FinInstnId>
              </CdtrAgt>
              <Cdtr>
                <Nm><xsl:value-of select="f:value(., 'creditorName')"/></Nm>
              </Cdtr>
              <CdtrAcct>
                <Id>
                  <IBAN><xsl:value-of select="f:value(., 'creditorIban')"/></IBAN>
                </Id>
              </CdtrAcct>
              <xsl:if test="f:value(., 'remittance') != ''">
                <RmtInf>
                  <Ustrd><xsl:value-of select="f:value(., 'remittance')"/></Ustrd>
                </RmtInf>
              </xsl:if>
            </CdtTrfTxInf>
          </xsl:for-each>
        </PmtInf>
      </CstmrCdtTrfInitn>
    </Document>
  </xsl:template>

</xsl:stylesheet>

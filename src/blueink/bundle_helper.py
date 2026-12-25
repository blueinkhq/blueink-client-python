import io
from base64 import b64encode
from os.path import basename
from typing import List

from blueink.model.bundles import (
    AutoPlacement,
    Bundle,
    Document,
    EnvelopeTemplate,
    EnvelopeTemplateFieldValue,
    Field,
    ImportedDocument,
    Packet,
    TemplateRef,
    TemplateRefAssignment,
    TemplateRefFieldValue,
    ValidationError,
)


class BundleHelper:
    def __init__(
        self,
        label: str = None,
        email_subject: str = None,
        email_message: str = None,
        in_order: bool = False,
        is_test: bool = False,
        custom_key: str = None,
        team: str = None,
        signing_brand: str = None,
        expires: str = None,
        tag_values: dict = None,
    ):
        """Helper class to aid building a Bundle.

        After documents/signers/fields added, use as_data() or as_json() to compile the Bundle either as a python dict or json string.

        Args:
            label:
            email_subject:
            email_message:
            in_order:
            is_test:
            custom_key:
            team:
            signing_brand:
            expires:
            tag_values: Optional dict mapping data flow tags to pre-filled values
        """
        self._label = label
        self._in_order = in_order
        self._email_subj = email_subject
        self._email_msg = email_message
        self._is_test = is_test
        self._cc_emails = []
        self._documents = {}
        self._packets = {}
        self._custom_key = custom_key
        self._team = team
        self._signing_brand = signing_brand
        self._expires = expires
        self._tag_values = tag_values
        self._envelope_template = None

        # for file uploads, index should match those in the document "file_index" field
        self.file_names = []
        self.file_types = []
        self.files = []

    def add_cc(self, email: str):
        self._cc_emails.append(email)

    def add_document_by_url(self, url: str, **additional_data) -> str:
        """Add a file using a URL

        Args:
            url:
            additional_data:

        Returns:
            Document Key
        """
        document = Document.create(file_url=url, **additional_data)
        self._documents[document.key] = document
        return document.key

    def add_document_by_path(self, file_path: str, **additional_data) -> str:
        """Add a file using a file path. File context used, should safely open/close file

        Args:
            file_path:
            additional_data:

        Returns:
            Document Key
        """
        filename = basename(file_path)

        with open(file_path, "rb") as file:
            b64str = b64encode(file.read()).decode("utf-8")

        return self.add_document_by_b64(filename, b64str, **additional_data)

    def add_document_by_file(self, file: io.FileIO, **additional_data) -> str:
        """Add a file using a file path. File context used, should safely open/close file

        Args:
            file:
            additional_data:

        Returns:
            Document Key
        """
        filename = file.name

        file.seek(0)
        b64str = b64encode(file.read()).decode("utf-8")
        file.flush()

        return self.add_document_by_b64(filename, b64str, **additional_data)

    def add_document_by_html(self, html_content: str, **additional_data) -> str:
        """Add a document using an HTML string for HTML-to-PDF conversion.

        Args:
            html_content: HTML content string
            additional_data: Optional additional kwargs (e.g., filename, html_fields_mode)

        Returns:
            Document Key
        """
        document = Document.create(file_html=html_content, **additional_data)
        self._documents[document.key] = document
        return document.key

    def add_document_by_b64(self, filename: str, b64str: str, **additional_data):
        """Add a file using a b64 string; utf-8 encoded

        Args:
            filename:
            b64str:
            additional_data:

        Returns:
            Document Key
        """
        file_index = len(self.files)

        document = Document.create(
            filename=filename, file_b64=b64str, **additional_data
        )
        print(f"doc -- {document.key}")
        self._documents[document.key] = document
        return document.key

    def add_document_by_bytearray(
        self, filename: str, byte_array: bytearray, **additional_data
    ) -> str:
        """Add a file using a python bytearray object

        Args:
            byte_array:
            filename:
            additional_data:

        Returns:
            Document Key
        """

        bytes = io.BytesIO(byte_array)
        with io.BufferedReader(bytes, len(byte_array)) as file:
            b64str = b64encode(file.read()).decode("utf-8")

        return self.add_document_by_b64(filename, b64str, **additional_data)

    def add_document_template(
        self,
        template_id: str,
        assignments: dict,
        initial_field_values: dict,
        **additional_data,
    ) -> str:
        """Create and add a template reference

        Args:
            template_id: Template UUID from BlueInk
            assignments: dict going from Role to signer ID
            initial_field_values: dict going from docfield key to initial value

        Returns:
            document key
        """
        if template_id in self._documents.keys():
            raise RuntimeError(
                f"Document/Template with id {template_id} already added."
            )

        assigns = []
        for role, signer in assignments.items():
            ref = TemplateRefAssignment.create(role=role, signer=signer)
            assigns.append(ref)

        vals = []
        for field_key, init_val in initial_field_values.items():
            fieldval = TemplateRefFieldValue.create(
                key=field_key, initial_value=init_val
            )
            vals.append(fieldval)

        template = TemplateRef.create(
            template_id=template_id,
            assignments=assigns,
            field_values=vals,
            **additional_data,
        )

        self._documents[template.key] = template
        return template.key

    def add_field(
        self,
        document_key: str,
        x: int,
        y: int,
        w: int,
        h: int,
        p: int,
        kind: str,
        editors: List[str] = None,
        label: str = None,
        v_pattern: str = None,
        v_min: int = None,
        v_max: int = None,
        v_regex: str = None,
        v_regex_msg: str = None,
        v_attachment_types: List[str] = None,
        data_flow_tag: str = None,
        key=None,
        **additional_data,
    ):
        """Create and add a field to a particular document.

        Args
            document:
            x:
            y:
            w:
            h:
            p:
            kind:
            label: Optional
            v_pattern: Optional
            v_min: Optional
            v_max: Optional
            v_regex: Optional regular expression for field validation
            v_regex_msg: Optional error message shown when v_regex validation fails
            v_attachment_types: Optional list of allowed attachment file extensions (only for kind='att')
            data_flow_tag: Optional data flow tag to associate with the field
            editors: Optional
            key: Optional
            additional_data: Optional and will append any additional kwargs to the json of the field

        Returns:
             Field key [str]
        """
        if document_key not in self._documents:
            raise RuntimeError(f"No document found with key {document_key}!")

        field = Field.create(
            x,
            y,
            w,
            h,
            p,
            kind,
            label=label,
            v_pattern=v_pattern,
            v_min=v_min,
            v_max=v_max,
            v_regex=v_regex,
            v_regex_msg=v_regex_msg,
            v_attachment_types=v_attachment_types,
            data_flow_tag=data_flow_tag,
            key=key,
            **additional_data,
        )
        for packet_key in editors:
            field.add_editor(packet_key)

        self._documents[document_key].add_field(field)
        return field.key

    def add_auto_placement(
        self,
        document_key: str,
        kind: str,
        search: str,
        w: int,
        h: int,
        offset_x: int = 0,
        offset_y: int = 0,
        editors: List[str] = None,
        page: int = None,
        v_attachment_types: List[str] = None,
        **additional_data,
    ):
        """Add an auto-placement field to a document.

        Auto-placement fields automatically search for text in the document and place
        the field at the found location with optional offsets.

        Args:
            document_key: Key of the document to add the auto-placement to
            kind: Field type (e.g., 'sig' for signature, 'inp' for input, 'ini' for initials)
            search: Text to search for in the document
            w: Width of the field
            h: Height of the field
            offset_x: Horizontal offset from the search text (default: 0)
            offset_y: Vertical offset from the search text (default: 0)
            editors: List of signer keys who can edit this field
            page: Optional page number to limit search to
            v_attachment_types: Optional list of allowed attachment file extensions (only for kind='att')
            additional_data: Optional additional kwargs to append to the auto-placement

        Returns:
            None (auto-placements don't have keys like regular fields)

        Example:
            # Add a signature field that searches for "Signature" text
            bh.add_auto_placement(
                document_key=doc_key,
                kind='sig',
                search='Signature',
                w=20,
                h=5,
                offset_x=-5,
                offset_y=2,
                editors=['signer-1']
            )
        """
        if document_key not in self._documents:
            raise RuntimeError(f"No document found with key {document_key}!")

        auto_placement = AutoPlacement.create(
            kind=kind,
            search=search,
            w=w,
            h=h,
            offset_x=offset_x,
            offset_y=offset_y,
            page=page,
            v_attachment_types=v_attachment_types,
            **additional_data,
        )

        if editors:
            for editor_key in editors:
                auto_placement.add_editor(editor_key)

        self._documents[document_key].add_auto_placement(auto_placement)

    def add_signer(
        self,
        name: str,
        email: str = None,
        phone: str = None,
        deliver_via: str = None,
        person_id=None,
        auth_sms: bool = False,
        auth_selfie: bool = False,
        auth_id: bool = False,
        order: int = None,
        key=None,
        requires_witness: bool = None,
        witness_nominated_by: str = None,
        **additional_data,
    ):
        """Create and add a signer. With at least an email xor phone number.

        Args:
            key:
            person_id: Optional
            name: Optional
            email: Optional
            phone: Optional
            auth_sms: Optional
            auth_selfie: Optional
            auth_id: Optional
            deliver_via: Optional
            order: Optional
            requires_witness: Optional
            witness_nominated_by: Optional
            additional_data: Optional and will append any additional kwargs to the json of the signer

        Returns:
             Packet key
        """
        if phone is None and email is None:
            raise ValidationError("Packet must have either an email or phone number")

        packet = Packet.create(
            name=name,
            person_id=person_id,
            email=email,
            phone=phone,
            auth_sms=auth_sms,
            auth_selfie=auth_selfie,
            auth_id=auth_id,
            deliver_via=deliver_via,
            order=order,
            key=key,
            requires_witness=requires_witness,
            witness_nominated_by=witness_nominated_by,
            **additional_data,
        )
        self._packets[packet.key] = packet
        return packet.key

    def assign_role(
        self, document_key: str, signer_key: str, role: str, **additional_data
    ):
        """Assign a signer to a particular role in a template

        Args:
            document_key:
            signer_key:
            role:
            additional_data: Optional and will append any additional kwargs to the json of the ref assignment
        """
        if document_key not in self._documents:
            raise RuntimeError(f"No document found with key {document_key}!")
        if type(self._documents[document_key]) is not TemplateRef:
            raise RuntimeError(
                f"Document found with key {document_key} is not a Template!"
            )
        if signer_key not in self._packets:
            raise RuntimeError(
                f"Signer {signer_key} does not have a corresponding packet"
            )

        assignment = TemplateRefAssignment.create(role, signer_key, **additional_data)
        self._documents[document_key].add_assignment(assignment)

    def set_value(self, document_key: str, key: str, value: str, **additional_data):
        """Set a field's value in a document.

        Args:
            document_key:
            key:
            value:
            additional_data: Optional and will append any additional kwargs to the json of the field value
        """
        if document_key not in self._documents:
            raise RuntimeError(f"No document found with key {document_key}!")
        if type(self._documents[document_key]) is not TemplateRef:
            raise RuntimeError(
                f"Document found with key {document_key} is not a Template!"
            )

        field_val = TemplateRefFieldValue.create(key, value, **additional_data)
        self._documents[document_key].field_values.append(field_val)

    def set_envelope_template(
        self, template_id: str, field_values: dict = None, **additional_data
    ):
        """Set the envelope template for this bundle.

        When using an envelope template, the template contains the complete envelope
        configuration including documents, signers, and field assignments.

        Args:
            template_id: Envelope template ID (format: T-xxxxxxxxxxx)
            field_values: Optional dict mapping field keys to initial values
            additional_data: Optional additional kwargs to append to the envelope template

        Example:
            bh = BundleHelper(label="Contract", is_test=True)
            bh.add_signer(name="John Doe", email="john@example.com", key="signer-1")
            bh.set_envelope_template(
                template_id="T-abc123",
                field_values={"company_name": "ACME Corp"}
            )
        """
        vals = []
        if field_values:
            for field_key, init_val in field_values.items():
                fieldval = EnvelopeTemplateFieldValue.create(
                    key=field_key, initial_value=init_val
                )
                vals.append(fieldval)

        self._envelope_template = EnvelopeTemplate.create(
            template_id=template_id,
            field_values=vals if vals else None,
            **additional_data,
        )

    def add_envelope_template_field_value(
        self, key: str, initial_value: str, document_key: str = None, **additional_data
    ):
        """Add a field value to the envelope template.

        Args:
            key: Field key in the envelope template
            initial_value: Initial value for the field
            document_key: Optional document key (documents[].key) to disambiguate
                a field key shared across multiple documents in the template
            additional_data: Optional additional kwargs

        Raises:
            RuntimeError: If no envelope template has been set
        """
        if self._envelope_template is None:
            raise RuntimeError(
                "No envelope template set. Call set_envelope_template() first."
            )

        field_val = EnvelopeTemplateFieldValue.create(
            key=key,
            initial_value=initial_value,
            document_key=document_key,
            **additional_data,
        )
        self._envelope_template.add_field_value(field_val)

    def _compile_bundle(self, **additional_data) -> Bundle:
        """
        Builds a Bundle object complete with all the packets (signers) and documents added through the course
        of this BundleHelper's usage cycle.

        :param additional_data: Optional and will append any additional kwargs to the json of the bundle
        :return:
        """
        packets = list(self._packets.values())
        documents = list(self._documents.values())
        bundle_out = Bundle.create(
            packets,
            documents,
            label=self._label,
            in_order=self._in_order,
            email_subject=self._email_subj,
            email_message=self._email_msg,
            is_test=self._is_test,
            cc_emails=self._cc_emails,
            custom_key=self._custom_key,
            team=self._team,
            signing_brand=self._signing_brand,
            expires=self._expires,
            tag_values=self._tag_values,
            **additional_data,
        )
        return bundle_out

    def as_data(self, **additional_data):
        """Return a Bundle as a python dictionary

        Args:
            additional_data: extra data to append to a bundle, as a dict

        Returns:
            Bundle as dictionary
        """
        bundle = self._compile_bundle(**additional_data)
        return bundle.model_dump(exclude_unset=True, exclude_none=True)

    def as_data_for_envelope_template(self, **additional_data):
        """Return data for creating a bundle from an envelope template.

        This method is used when creating a bundle from an envelope template.
        It returns a dictionary with packets and envelope_template fields.

        Args:
            additional_data: extra data to append to the request, as a dict

        Returns:
            Dictionary suitable for create_from_envelope_template endpoint

        Raises:
            RuntimeError: If no envelope template has been set

        Example:
            bh = BundleHelper(label="Contract", is_test=True)
            bh.add_signer(name="John Doe", email="john@example.com", key="signer-1")
            bh.set_envelope_template("T-abc123", {"company_name": "ACME"})
            data = bh.as_data_for_envelope_template()
        """
        if self._envelope_template is None:
            raise RuntimeError(
                "No envelope template set. Call set_envelope_template() first."
            )

        packets = list(self._packets.values())
        result = {
            "packets": [
                p.model_dump(exclude_unset=True, exclude_none=True) for p in packets
            ],
            "envelope_template": self._envelope_template.model_dump(
                exclude_unset=True, exclude_none=True
            ),
        }

        # Add optional bundle fields
        if self._label:
            result["label"] = self._label
        if self._is_test is not None:
            result["is_test"] = self._is_test
        if self._email_subj:
            result["email_subject"] = self._email_subj
        if self._email_msg:
            result["email_message"] = self._email_msg
        if self._cc_emails:
            result["cc_emails"] = self._cc_emails
        if self._custom_key:
            result["custom_key"] = self._custom_key
        if self._team:
            result["team"] = self._team
        if self._signing_brand:
            result["signing_brand"] = self._signing_brand

        # Add any additional data
        result.update(additional_data)

        return result

    def as_json(self, **additional_data):
        """Return a Bundle as a json

        Args:
            additional_data: extra data to append to a bundle, as a dict

        Returns:
            Bundle as json
        """
        bundle = self._compile_bundle(**additional_data)
        return bundle.model_dump_json(exclude_unset=True, exclude_none=True)
